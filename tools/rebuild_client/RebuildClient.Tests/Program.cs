using System.Buffers.Binary;
using System.Text;
using Dinklepack.RebuildClient.Formats;
using Dinklepack.RebuildClient.Graph;
using Dinklepack.RebuildClient.Output;
using Dinklepack.RebuildClient.Dbc;

namespace Dinklepack.RebuildClient.Tests;

internal static class Program
{
    private static readonly List<(string Name, Action Test)> Tests =
    [
        ("logical path normalization", TestLogicalPaths),
        ("cross-directory and case-insensitive resolution", TestCrossDirectoryResolution),
        ("deterministic duplicate resolution", TestDuplicateResolution),
        ("ambiguous basename is never guessed", TestAmbiguousBasename),
        ("M2 texture, skin, and animation dependencies", TestM2Dependencies),
        ("WDT x/y tile convention", TestWdtDependencies),
        ("ADT offset tables and placements", TestAdtDependencies),
        ("WMO groups, textures, skybox, and doodads", TestWmoDependencies),
        ("malformed binaries fail closed", TestMalformedInputs),
        ("dry-run leaves output untouched", TestDryRunOutputSafety),
        ("normal output commits byte-for-byte", TestNormalOutputCommit),
        ("populated output requires authorization", TestOutputAuthorization),
        ("authorized replacement is transactional", TestAuthorizedReplacement),
        ("output mutation during confirmation is refused", TestOutputMutationDuringConfirmation),
        ("changed source fingerprint is refused", TestChangedSourceRefusal),
        ("case-insensitive output collision is rejected", TestOutputCollision),
        ("root-only map follows WDT MAIN", TestRootOnlyMapWdtClosure),
        ("both curated top-level trees are rooted", TestBothCuratedTrees)
    ];

    public static int Main()
    {
        int failed = 0;
        foreach ((string name, Action test) in Tests)
        {
            try
            {
                test();
                Console.WriteLine($"PASS  {name}");
            }
            catch (Exception exception)
            {
                ++failed;
                Console.Error.WriteLine($"FAIL  {name}: {exception.Message}");
            }
        }

        Console.WriteLine($"{Tests.Count - failed}/{Tests.Count} tests passed.");
        return failed == 0 ? 0 : 1;
    }

    private static void TestLogicalPaths()
    {
        Equal("Creature\\Fire\\Glow.blp", LogicalPath.NormalizeReference(" Creature/Fire/Glow.blp "));
        Equal("Creature\\Fire\\Model.m2", LogicalPath.NormalizeReference("Creature\\Fire\\Model.MDX"));
        Equal("Creature\\Fire\\Model.m2", LogicalPath.NormalizeReference("Creature\\Fire\\Model.mdl"));
        Throws<ArgumentException>(() => LogicalPath.NormalizeReference("..\\escape.blp"));
        Throws<ArgumentException>(() => LogicalPath.NormalizeReference("C:\\escape.blp"));
    }

    private static void TestCrossDirectoryResolution()
    {
        WithWarehouse(root =>
        {
            Write(root, "Spells\\SomeFireball.m2", [1]);
            string texture = Write(root,
                "Reforged Patch D converted\\Creature\\FireElemental\\RandomFireTexture.blp", [2, 3]);
            Write(root, "Reforged Patch D converted\\Creature\\FireElemental\\UnrelatedTexture.blp", [4]);

            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            var diagnostics = new RunDiagnostics();
            var resolver = new AssetResolver(catalog, diagnostics);
            ResolutionResult result = resolver.Resolve(Request("CREATURE/FIREELEMENTAL/RANDOMFIRETEXTURE.BLP"));

            Equal(ResolutionStatus.Resolved, result.Status);
            Equal(Path.GetFullPath(texture), result.Selected?.PhysicalPath);
            Equal("CREATURE\\FIREELEMENTAL\\RANDOMFIRETEXTURE.BLP", result.LogicalPath);
            True(catalog.Files.All(file =>
                !file.PhysicalPath.EndsWith("UnrelatedTexture.blp", StringComparison.Ordinal) ||
                file.Id != result.Selected?.Id));
        });
    }

    private static void TestDuplicateResolution()
    {
        WithWarehouse(root =>
        {
            string oldPath = Write(root, "Old Patch\\Creature\\Foo\\Glow.blp", [1]);
            string newPath = Write(root, "New Patch\\Creature\\Foo\\Glow.blp", [2]);
            File.SetLastWriteTimeUtc(oldPath, new DateTime(2024, 1, 1, 0, 0, 0, DateTimeKind.Utc));
            File.SetLastWriteTimeUtc(newPath, new DateTime(2025, 1, 1, 0, 0, 0, DateTimeKind.Utc));

            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            var diagnostics = new RunDiagnostics();
            ResolutionResult result = new AssetResolver(catalog, diagnostics)
                .Resolve(Request("Creature\\Foo\\Glow.blp"));

            Equal(ResolutionStatus.Resolved, result.Status);
            Equal(Path.GetFullPath(newPath), result.Selected?.PhysicalPath);
            Equal(1, diagnostics.DuplicateDecisions.Count);
            True(diagnostics.DuplicateDecisions[0].Rule.Contains("Newest", StringComparison.Ordinal));
        });
    }

    private static void TestAmbiguousBasename()
    {
        WithWarehouse(root =>
        {
            Write(root, "Patch A\\Creature\\Foo\\Glow.blp", [1]);
            Write(root, "Patch B\\Spells\\Bar\\Glow.blp", [1]);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            var diagnostics = new RunDiagnostics();
            ResolutionResult result = new AssetResolver(catalog, diagnostics).Resolve(Request("Glow.blp"));

            Equal(ResolutionStatus.Ambiguous, result.Status);
            Equal(2, result.Candidates.Count);
            Equal(1, diagnostics.AmbiguousDependencies.Count);
        });
    }

    private static void TestM2Dependencies()
    {
        byte[] data = BuildM2("Creature\\FireElemental\\RandomFireTexture.blp", 2, 5, 2);
        FormatParseResult result = FormatParsers.ParseM2("Spells\\SomeFireball.m2", data);
        True(result.Success);
        DependencyPaths(result,
            "Creature\\FireElemental\\RandomFireTexture.blp",
            "Spells\\SomeFireball00.skin",
            "Spells\\SomeFireball01.skin",
            "Spells\\SomeFireball0005-02.anim");

        byte[] wrapped = Chunk("MD21", data);
        FormatParseResult md21 = FormatParsers.ParseM2("Spells\\SomeFireball.m2", wrapped);
        True(md21.Success);
        DependencyPaths(md21, "Creature\\FireElemental\\RandomFireTexture.blp");
    }

    private static void TestWdtDependencies()
    {
        byte[] main = new byte[64 * 64 * 8];
        BinaryPrimitives.WriteUInt32LittleEndian(main.AsSpan((3 * 64 + 2) * 8, 4), 1);
        byte[] data = Chunk("NIAM", main);
        FormatParseResult result = FormatParsers.ParseWdt(
            "World\\Maps\\TestMap\\TestMap.wdt", data, new HashSet<WorldTile> { new(2, 3) });
        True(result.Success);
        DependencyPaths(result, "World\\Maps\\TestMap\\TestMap_2_3.adt");
        False(result.Dependencies.Any(value => value.RequestedPath.EndsWith("_3_2.adt", StringComparison.Ordinal)));

        FormatParseResult rootOnly = FormatParsers.ParseWdt("World\\Maps\\TestMap\\TestMap.wdt", data);
        DependencyPaths(rootOnly, "World\\Maps\\TestMap\\TestMap_2_3.adt");
    }

    private static void TestAdtDependencies()
    {
        byte[] data = Combine(
            Chunk("XETM", NullStrings("World\\Tileset\\Stone.blp")),
            Chunk("XDMM", NullStrings("Spells\\Placed.m2", "Spells\\Unused.m2")),
            Chunk("DIMM", UInts(0, (uint)("Spells\\Placed.m2".Length + 1))),
            Chunk("FDDM", Record(36, (0, 0u))),
            Chunk("OMWM", NullStrings("World\\Wmo\\Root.wmo", "World\\Wmo\\Unused.wmo")),
            Chunk("DIWM", UInts(0, (uint)("World\\Wmo\\Root.wmo".Length + 1))),
            Chunk("FDOM", Record(64, (0, 0u))));

        FormatParseResult result = FormatParsers.ParseAdt("World\\Maps\\Test\\Test_2_3.adt", data);
        True(result.Success);
        DependencyPaths(result,
            "World\\Tileset\\Stone.blp",
            "Spells\\Placed.m2",
            "World\\Wmo\\Root.wmo");
        False(result.Dependencies.Any(value => value.RequestedPath.Contains("Unused", StringComparison.Ordinal)));
    }

    private static void TestWmoDependencies()
    {
        byte[] textures = NullStrings("World\\Textures\\A.blp", "World\\Textures\\B.blp");
        uint secondOffset = (uint)("World\\Textures\\A.blp".Length + 1);
        byte[] material = Record(0x40, (0x0c, 0u), (0x18, secondOffset), (0x24, 0x3f80_0000u));
        byte[] header = Record(0x40, (4, 2u));
        byte[] data = Combine(
            Chunk("DHOM", header),
            Chunk("XTOM", textures),
            Chunk("TMOM", material),
            Chunk("BSOM", NullStrings("Environments\\Stars\\Sky.m2")),
            Chunk("NDOM", NullStrings("Creature\\Doodad\\Placed.m2")),
            Chunk("DDOM", Record(0x28, (0, 0u))));

        FormatParseResult result = FormatParsers.ParseWmo("World\\Wmo\\Root.wmo", data);
        True(result.Success);
        DependencyPaths(result,
            "World\\Wmo\\Root_000.wmo",
            "World\\Wmo\\Root_001.wmo",
            "World\\Textures\\A.blp",
            "World\\Textures\\B.blp",
            "Environments\\Stars\\Sky.m2",
            "Creature\\Doodad\\Placed.m2");
        Equal(6, result.Dependencies.Count);
    }

    private static void TestMalformedInputs()
    {
        FormatParseResult m2 = FormatParsers.ParseM2("Spells\\Broken.m2", "MD20"u8.ToArray());
        False(m2.Success);
        FormatParseResult wmo = FormatParsers.ParseWmo("World\\Broken.wmo", [1, 2, 3]);
        False(wmo.Success);
        WdbcParseResult dbc = WdbcReader.Parse("WDBC"u8.ToArray());
        False(dbc.Success);
    }

    private static void TestDryRunOutputSafety()
    {
        WithWarehouse(root =>
        {
            string source = Write(root, "Spells\\Leaf.blp", [1, 2, 3]);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            FileCandidate candidate = catalog.Files.Single();
            string parent = Path.Combine(Path.GetTempPath(), "RebuildClient.Tests");
            string output = Path.Combine(parent, "output-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(output);
            string sentinel = Write(output, "sentinel.txt", [9]);
            var node = new RebuildNode(1, "Spells\\Leaf.blp", source,
                new SourceFingerprint(candidate.Length, candidate.LastWriteTimeUtc, candidate.Attributes),
                false, candidate.Id, [1], [1], []);
            var plan = new RebuildPlan(
                [node],
                [new RebuildEdge(1, null, 1, node.LogicalPath, "test", "test", "test",
                    EvidenceConfidence.Explicit, false, [1], ResolutionStatus.Resolved, "test", null)],
                [new RebuildRoot(1, "test", "test", node.LogicalPath, "test", EvidenceConfidence.Explicit)],
                [new DependencyChain(1, 1, [1], [node.LogicalPath])],
                [], [], [], [], [], [], [], [], catalog.RootPath, catalog.Files, [candidate.Id]);

            RebuildOutputResult result = RebuildOutputWriter.Write(plan,
                new RebuildOutputOptions(output, true, false));
            True(File.Exists(sentinel));
            Equal(1, Directory.EnumerateFiles(output, "*", SearchOption.AllDirectories).Count());
            True(Directory.Exists(result.ReportsPath));
            Directory.Delete(result.ReportsPath, recursive: true);
            Directory.Delete(output, recursive: true);
        });
    }

    private static void TestNormalOutputCommit()
    {
        WithWarehouse(root =>
        {
            byte[] bytes = [1, 2, 3, 4];
            Write(root, "Spells\\Leaf.blp", bytes);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            RebuildPlan plan = SingleAssetPlan(catalog);
            string output = Path.Combine(
                Path.GetTempPath(), "RebuildClient.Tests", "commit-" + Guid.NewGuid().ToString("N"));
            RebuildOutputResult result = RebuildOutputWriter.Write(plan,
                new RebuildOutputOptions(output, false, false));
            Equal(bytes, File.ReadAllBytes(Path.Combine(output, "Spells", "Leaf.blp")),
                (left, right) => left.SequenceEqual(right));
            True(File.Exists(Path.Combine(result.ReportsPath, "manifest.csv")));
            Directory.Delete(output, recursive: true);
        });
    }

    private static void TestOutputAuthorization()
    {
        WithWarehouse(root =>
        {
            Write(root, "Spells\\Leaf.blp", [1]);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            RebuildPlan plan = SingleAssetPlan(catalog);
            string output = Path.Combine(
                Path.GetTempPath(), "RebuildClient.Tests", "auth-" + Guid.NewGuid().ToString("N"));
            Write(output, "existing.txt", [9]);
            Throws<OutputAuthorizationException>(() => RebuildOutputWriter.Write(plan,
                new RebuildOutputOptions(output, false, false)));
            True(File.Exists(Path.Combine(output, "existing.txt")));
            Directory.Delete(output, recursive: true);
        });
    }

    private static void TestAuthorizedReplacement()
    {
        WithWarehouse(root =>
        {
            Write(root, "Spells\\Leaf.blp", [1, 2]);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            RebuildPlan plan = SingleAssetPlan(catalog);
            string output = Path.Combine(
                Path.GetTempPath(), "RebuildClient.Tests", "replace-" + Guid.NewGuid().ToString("N"));
            Write(output, "existing.txt", [9]);
            RebuildOutputWriter.Write(plan, new RebuildOutputOptions(output, false, true));
            False(File.Exists(Path.Combine(output, "existing.txt")));
            Equal(new byte[] { 1, 2 }, File.ReadAllBytes(Path.Combine(output, "Spells", "Leaf.blp")),
                (left, right) => left.SequenceEqual(right));
            Directory.Delete(output, recursive: true);
        });
    }

    private static void TestOutputMutationDuringConfirmation()
    {
        WithWarehouse(root =>
        {
            Write(root, "Spells\\Leaf.blp", [1, 2]);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            RebuildPlan plan = SingleAssetPlan(catalog);
            string output = Path.Combine(
                Path.GetTempPath(), "RebuildClient.Tests", "confirm-race-" + Guid.NewGuid().ToString("N"));
            Write(output, "existing.txt", [9]);
            bool prompted = false;

            Throws<RebuildOutputException>(() => RebuildOutputWriter.Write(plan,
                new RebuildOutputOptions(output, false, false, ConfirmOverwrite: path =>
                {
                    prompted = true;
                    Write(path, "late-change.txt", [8]);
                    return true;
                })));

            True(prompted);
            True(File.Exists(Path.Combine(output, "existing.txt")));
            True(File.Exists(Path.Combine(output, "late-change.txt")));
            False(File.Exists(Path.Combine(output, "Spells", "Leaf.blp")));
            Directory.Delete(output, recursive: true);
        });
    }

    private static void TestChangedSourceRefusal()
    {
        WithWarehouse(root =>
        {
            string source = Write(root, "Spells\\Leaf.blp", [1]);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            RebuildPlan plan = SingleAssetPlan(catalog);
            File.WriteAllBytes(source, [1, 2]);
            string output = Path.Combine(
                Path.GetTempPath(), "RebuildClient.Tests", "changed-" + Guid.NewGuid().ToString("N"));
            Throws<SourceChangedException>(() => RebuildOutputWriter.Write(plan,
                new RebuildOutputOptions(output, true, false)));
            False(Directory.Exists(output));
        });
    }

    private static void TestOutputCollision()
    {
        WithWarehouse(root =>
        {
            Write(root, "Spells\\Leaf.blp", [1]);
            Write(root, "Spells\\Other.blp", [2]);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            FileCandidate first = catalog.Files[0];
            FileCandidate second = catalog.Files[1];
            RebuildNode[] nodes =
            [
                Node(1, "Spells\\Leaf.blp", first),
                Node(2, "spells\\LEAF.BLP", second)
            ];
            var plan = new RebuildPlan(nodes, [], [], [], [], [], [], [], [], [], [], [], catalog.RootPath,
                catalog.Files, [first.Id, second.Id]);
            string output = Path.Combine(
                Path.GetTempPath(), "RebuildClient.Tests", "collision-" + Guid.NewGuid().ToString("N"));
            Throws<OutputCollisionException>(() => RebuildOutputWriter.Write(plan,
                new RebuildOutputOptions(output, true, false)));
            False(Directory.Exists(output));
        });
    }

    private static void TestRootOnlyMapWdtClosure()
    {
        WithWarehouse(root =>
        {
            byte[] main = new byte[64 * 64 * 8];
            BinaryPrimitives.WriteUInt32LittleEndian(main.AsSpan((3 * 64 + 2) * 8, 4), 1);
            Write(root, "World\\Maps\\TestMap\\TestMap.wdt", Chunk("NIAM", main));
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            var dbcRoots = new DbcRootResult();
            dbcRoots.AssetRequests.Add(new ResolutionRequest(
                "World\\Maps\\TestMap\\TestMap.wdt", "map-wdt", "root-only map", "test map",
                EvidenceConfidence.Conservative, AllowUniqueBasenameFallback: false));
            dbcRoots.MapDecisions.Add(new MapDecision(
                1, "TestMap", ["mmap root"], [], "World\\Maps\\TestMap\\TestMap.wdt",
                "root-only conservative map root"));
            ProjectMapEvidence evidence = EmptyMapEvidence([1]);
            var diagnostics = new RunDiagnostics();
            var request = new GraphBuildRequest(catalog, new AssetResolver(catalog, diagnostics), dbcRoots,
                evidence, Path.Combine(root, "dbc"), diagnostics);
            Directory.CreateDirectory(request.AuthoritativeDbcPath);

            RebuildPlan plan = new ReachabilityGraphBuilder(request).Build();
            True(plan.Missing.Any(value => value.RequestedPath.Equals(
                "World\\Maps\\TestMap\\TestMap_2_3.adt", StringComparison.OrdinalIgnoreCase)));
        });
    }

    private static void TestBothCuratedTrees()
    {
        WithWarehouse(root =>
        {
            Write(root, "Item\\One.blp", [1]);
            Write(root, "Spells\\Two.blp", [2]);
            WarehouseCatalog catalog = WarehouseCatalog.Build(root);
            var diagnostics = new RunDiagnostics();
            string dbc = Path.Combine(root, "dbc");
            Directory.CreateDirectory(dbc);
            var request = new GraphBuildRequest(catalog, new AssetResolver(catalog, diagnostics),
                new DbcRootResult(), EmptyMapEvidence([]), dbc, diagnostics);
            RebuildPlan plan = new ReachabilityGraphBuilder(request).Build();
            True(plan.Nodes.Any(value =>
                value.LogicalPath.Equals("Item\\One.blp", StringComparison.OrdinalIgnoreCase)));
            True(plan.Nodes.Any(value =>
                value.LogicalPath.Equals("Spells\\Two.blp", StringComparison.OrdinalIgnoreCase)));
        });
    }

    private static ProjectMapEvidence EmptyMapEvidence(IEnumerable<uint> rootOnly) =>
        new(new HashSet<uint>(), rootOnly.ToHashSet(),
            new Dictionary<uint, IReadOnlyList<MapTile>>(),
            new Dictionary<uint, IReadOnlyList<string>>());

    private static RebuildPlan SingleAssetPlan(WarehouseCatalog catalog)
    {
        FileCandidate candidate = catalog.Files.Single();
        RebuildNode node = Node(1, "Spells\\Leaf.blp", candidate);
        return new RebuildPlan([node], [], [], [], [], [], [], [], [], [], [], [], catalog.RootPath,
            catalog.Files, [candidate.Id]);
    }

    private static RebuildNode Node(int id, string logicalPath, FileCandidate candidate) =>
        new(id, logicalPath, candidate.PhysicalPath,
            new SourceFingerprint(candidate.Length, candidate.LastWriteTimeUtc, candidate.Attributes),
            false, candidate.Id, [], [], []);

    private static ResolutionRequest Request(string path) =>
        new(path, "test", "test root", "test", EvidenceConfidence.Explicit);

    private static byte[] BuildM2(string texturePath, uint views, ushort animationId, ushort variationId)
    {
        const int animationOffset = 0x80;
        const int textureOffset = 0xc0;
        const int pathOffset = 0xd0;
        byte[] path = Encoding.UTF8.GetBytes(texturePath + "\0");
        byte[] data = new byte[pathOffset + path.Length];
        "MD20"u8.CopyTo(data);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(0x1c, 4), 1);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(0x20, 4), animationOffset);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(0x44, 4), views);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(0x50, 4), 1);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(0x54, 4), textureOffset);
        BinaryPrimitives.WriteUInt16LittleEndian(data.AsSpan(animationOffset, 2), animationId);
        BinaryPrimitives.WriteUInt16LittleEndian(data.AsSpan(animationOffset + 2, 2), variationId);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(animationOffset + 0x0c, 4), 0);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(textureOffset, 4), 0);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(textureOffset + 8, 4), (uint)path.Length);
        BinaryPrimitives.WriteUInt32LittleEndian(data.AsSpan(textureOffset + 12, 4), pathOffset);
        path.CopyTo(data.AsSpan(pathOffset));
        return data;
    }

    private static byte[] Chunk(string id, byte[] payload)
    {
        Equal(4, id.Length);
        byte[] result = new byte[8 + payload.Length];
        Encoding.ASCII.GetBytes(id).CopyTo(result, 0);
        BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(4, 4), (uint)payload.Length);
        payload.CopyTo(result, 8);
        return result;
    }

    private static byte[] NullStrings(params string[] values) =>
        values.SelectMany(value => Encoding.UTF8.GetBytes(value + "\0")).ToArray();

    private static byte[] UInts(params uint[] values)
    {
        byte[] result = new byte[values.Length * 4];
        for (int i = 0; i < values.Length; ++i)
            BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(i * 4, 4), values[i]);
        return result;
    }

    private static byte[] Record(int size, params (int Offset, uint Value)[] values)
    {
        byte[] result = new byte[size];
        foreach ((int offset, uint value) in values)
            BinaryPrimitives.WriteUInt32LittleEndian(result.AsSpan(offset, 4), value);
        return result;
    }

    private static byte[] Combine(params byte[][] values)
    {
        byte[] result = new byte[values.Sum(value => value.Length)];
        int offset = 0;
        foreach (byte[] value in values)
        {
            value.CopyTo(result, offset);
            offset += value.Length;
        }
        return result;
    }

    private static string Write(string root, string relative, byte[] bytes)
    {
        string path = Path.Combine(root, relative);
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllBytes(path, bytes);
        return path;
    }

    private static void WithWarehouse(Action<string> action)
    {
        string root = Path.Combine(Path.GetTempPath(), "RebuildClient.Tests", Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(root);
        try
        {
            action(root);
        }
        finally
        {
            string expectedParent = Path.GetFullPath(Path.Combine(Path.GetTempPath(), "RebuildClient.Tests")) +
                                    Path.DirectorySeparatorChar;
            string resolved = Path.GetFullPath(root);
            if (!resolved.StartsWith(expectedParent, StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException(
                    "Refusing to remove a test directory outside the expected temp root.");
            }
            Directory.Delete(resolved, recursive: true);
        }
    }

    private static void DependencyPaths(FormatParseResult result, params string[] expected)
    {
        var actual = result.Dependencies
            .Select(value => value.RequestedPath)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        foreach (string path in expected)
            True(actual.Contains(path), $"Expected dependency '{path}'. Actual: {string.Join(", ", actual)}");
    }

    private static void True(bool condition, string message = "Expected true.")
    {
        if (!condition)
            throw new InvalidOperationException(message);
    }

    private static void False(bool condition, string message = "Expected false.") => True(!condition, message);

    private static void Equal<T>(T expected, T actual)
    {
        if (!EqualityComparer<T>.Default.Equals(expected, actual))
            throw new InvalidOperationException($"Expected '{expected}', got '{actual}'.");
    }

    private static void Equal<T>(T expected, T actual, Func<T, T, bool> comparison)
    {
        if (!comparison(expected, actual))
            throw new InvalidOperationException("Values did not compare equal.");
    }

    private static void Throws<TException>(Action action) where TException : Exception
    {
        try
        {
            action();
        }
        catch (TException)
        {
            return;
        }
        throw new InvalidOperationException($"Expected {typeof(TException).Name}.");
    }
}
