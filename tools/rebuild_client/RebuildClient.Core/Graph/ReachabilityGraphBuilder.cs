using System.Diagnostics;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using Dinklepack.RebuildClient.Formats;
using DbcMapTile = Dinklepack.RebuildClient.Dbc.MapTile;
using MapDecision = Dinklepack.RebuildClient.Dbc.MapDecision;
using WorldTile = Dinklepack.RebuildClient.Formats.WorldTile;

namespace Dinklepack.RebuildClient.Graph;

/// <summary>Builds the fixed-point asset graph without modifying either source tree.</summary>
public sealed class ReachabilityGraphBuilder
{
    private static readonly HashSet<string> CuratedRootExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".m2", ".mdx", ".skin", ".blp", ".anim", ".phys", ".wmo", ".adt", ".wdt",
        ".wav", ".mp3", ".ogg", ".tga", ".avi"
    };

    private static readonly HashSet<string> DependencyBearingExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".m2", ".mdx", ".wmo", ".adt", ".wdt"
    };

    private readonly GraphBuildRequest _request;
    private readonly Action<string>? _progress;
    private readonly List<MutableRoot> _roots = [];
    private readonly List<MutableNode> _nodes = [];
    private readonly List<MutableEdge> _edges = [];
    private readonly Dictionary<string, int> _nodeByLogicalPath = new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, int> _edgeByKey = new(StringComparer.Ordinal);
    private readonly Dictionary<(int NodeId, int RootId), MutableChain> _chains = [];
    private readonly Dictionary<(int NodeId, int RootId), int> _expandedChainLengths = [];
    private readonly Dictionary<int, IReadOnlyList<DependencyReference>> _dependenciesByNode = [];
    private readonly Queue<PendingRequest> _pendingRequests = [];
    private readonly Queue<(int NodeId, int RootId)> _pendingExpansions = [];
    private readonly List<GraphFormatDiagnostic> _formatDiagnostics = [];
    private readonly List<string> _warnings = [];
    private readonly Dictionary<string, IReadOnlyList<MapDecision>> _mapsByWdt =
        new(StringComparer.OrdinalIgnoreCase);
    private readonly Stopwatch _progressTimer = Stopwatch.StartNew();
    private CancellationToken _cancellationToken;

    public ReachabilityGraphBuilder(GraphBuildRequest request, Action<string>? progress = null)
    {
        _request = request ?? throw new ArgumentNullException(nameof(request));
        _progress = progress;

        _mapsByWdt = request.DbcRoots.MapDecisions
            .GroupBy(decision => NormalizeForLookup(decision.WdtLogicalPath), StringComparer.OrdinalIgnoreCase)
            .ToDictionary(
                group => group.Key,
                group => (IReadOnlyList<MapDecision>)group
                    .OrderBy(decision => decision.MapId)
                    .ToArray(),
                StringComparer.OrdinalIgnoreCase);
    }

    public RebuildPlan Build(CancellationToken cancellationToken = default)
    {
        _cancellationToken = cancellationToken;
        SeedCuratedRoots();
        SeedAuthoritativeDbcs();
        SeedDbcRequests();

        while (_pendingRequests.Count != 0 || _pendingExpansions.Count != 0)
        {
            cancellationToken.ThrowIfCancellationRequested();
            while (_pendingRequests.TryDequeue(out PendingRequest? pending))
            {
                ProcessRequest(pending);
                ReportProgress();
            }

            if (_pendingExpansions.TryDequeue(out (int NodeId, int RootId) expansion))
            {
                ExpandNode(expansion.NodeId, expansion.RootId);
                ReportProgress();
            }
        }

        _progress?.Invoke(
            $"Reachability closure complete: {_nodes.Count:N0} assets, {_edges.Count:N0} dependency edges.");
        return Freeze();
    }

    private void SeedCuratedRoots()
    {
        _progress?.Invoke("Discovering explicit Item and Spells roots...");
        string[] logicalPaths = _request.Warehouse.Files
            .Where(file => IsPhysicalTopLevelCuratedPath(file.RelativePath))
            .Select(file => LogicalPath.NormalizeReference(file.RelativePath, translateMdx: false))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .OrderBy(path => path, StringComparer.OrdinalIgnoreCase)
            .ThenBy(path => path, StringComparer.Ordinal)
            .ToArray();

        foreach (string logicalPath in logicalPaths)
        {
            _cancellationToken.ThrowIfCancellationRequested();
            var request = new ResolutionRequest(
                logicalPath,
                "curated-client-asset",
                "Explicit asset in a curated Item or Spells client tree",
                $"warehouse curated tree: {logicalPath}",
                EvidenceConfidence.Explicit);
            int rootId = AddRoot(
                "curated-client-asset",
                request.Locator,
                logicalPath,
                request.Reason,
                request.Confidence);
            _pendingRequests.Enqueue(new PendingRequest(null, request, rootId));
        }

        _progress?.Invoke($"Explicit curated roots: {logicalPaths.Length:N0} logical assets.");
        _warnings.Add(
            "Curated root policy selected every supported asset in exact physical top-level Item and Spells trees.");
    }

    private void SeedAuthoritativeDbcs()
    {
        _progress?.Invoke("Adding authoritative DBC files to the client plan...");
        string[] dbcPaths = Directory.EnumerateFiles(
                _request.AuthoritativeDbcPath,
                "*.dbc",
                SearchOption.TopDirectoryOnly)
            .OrderBy(path => Path.GetFileName(path), StringComparer.OrdinalIgnoreCase)
            .ThenBy(path => Path.GetFileName(path), StringComparer.Ordinal)
            .ToArray();

        foreach (string physicalPath in dbcPaths)
        {
            _cancellationToken.ThrowIfCancellationRequested();
            var info = new FileInfo(physicalPath);
            info.Refresh();
            if ((info.Attributes & FileAttributes.ReparsePoint) != 0)
            {
                _warnings.Add($"Skipped authoritative DBC reparse point: {physicalPath}");
                continue;
            }

            string logicalPath = $"DBFilesClient\\{info.Name}";
            int rootId = AddRoot(
                "authoritative-dbc-file",
                physicalPath,
                logicalPath,
                "Authoritative project DBC copied into the normal client directory",
                EvidenceConfidence.Authoritative);
            AddDirectNode(logicalPath, physicalPath, SourceFingerprint.From(info), rootId);
        }

        _progress?.Invoke($"Authoritative DBC copy roots: {dbcPaths.Length:N0} files.");
    }

    private void SeedDbcRequests()
    {
        foreach (ResolutionRequest request in _request.DbcRoots.AssetRequests
                     .OrderBy(item => item.RequestedPath, StringComparer.OrdinalIgnoreCase)
                     .ThenBy(item => item.RequestedPath, StringComparer.Ordinal)
                     .ThenBy(item => item.DependencyKind, StringComparer.Ordinal)
                     .ThenBy(item => item.Locator, StringComparer.Ordinal)
                     .ThenBy(item => item.Reason, StringComparer.Ordinal))
        {
            _cancellationToken.ThrowIfCancellationRequested();
            int rootId = AddRoot(
                request.DependencyKind,
                request.Locator,
                request.RequestedPath,
                request.Reason,
                request.Confidence);
            _pendingRequests.Enqueue(new PendingRequest(null, request, rootId));
        }
    }

    private void ProcessRequest(PendingRequest pending)
    {
        if (pending.Request.DependencyKind.Equals(
                "dbc-liquid-texture-template", StringComparison.OrdinalIgnoreCase) ||
            pending.Request.RequestedPath.Contains("%d", StringComparison.Ordinal))
        {
            ExpandTemplateRequest(pending);
            return;
        }

        string edgeKey = EdgeKey(pending.ParentNodeId, pending.Request, pending.StructuralCompanion);
        if (_edgeByKey.TryGetValue(edgeKey, out int existingEdgeId))
        {
            AttachRootToExistingEdge(_edges[existingEdgeId], pending.RootId);
            return;
        }

        ResolutionResult resolution = Resolve(pending);
        int? childNodeId = null;
        string? detail = resolution.Detail;
        string method = resolution.Method;

        if (resolution.Status == ResolutionStatus.Resolved &&
            resolution.Selected is not null && resolution.LogicalPath is not null)
        {
            childNodeId = GetOrAddWarehouseNode(resolution.LogicalPath, resolution.Selected);
            MutableNode selectedNode = _nodes[childNodeId.Value];
            if (!PathEquals(selectedNode.SourcePhysicalPath, resolution.Selected.PhysicalPath))
            {
                method += "+graph-selection-conflict";
                detail = $"Logical path was already frozen from '{selectedNode.SourcePhysicalPath}'. " +
                         $"The context-preferred candidate '{resolution.Selected.PhysicalPath}' could not coexist at " +
                         "the same case-insensitive output path; the first deterministic graph selection was retained.";
                _warnings.Add($"Output generation conflict for '{resolution.LogicalPath}': {detail}");
            }
        }

        var edge = new MutableEdge(
            _edges.Count,
            pending.ParentNodeId,
            childNodeId,
            pending.Request,
            resolution.Status,
            method,
            detail,
            pending.StructuralCompanion,
            resolution.Candidates.Select(candidate => candidate.PhysicalPath).ToArray());
        edge.RootIds.Add(pending.RootId);
        _edges.Add(edge);
        _edgeByKey.Add(edgeKey, edge.Id);
        LinkEdge(edge);

        if (childNodeId is not null)
            AttachChain(childNodeId.Value, pending.RootId, edge.Id, pending.ParentNodeId);
        else
            EnqueueMapFallbacksForUnresolvedWdt(edge, pending.RootId);
    }

    private ResolutionResult Resolve(PendingRequest pending)
    {
        ResolutionRequest request = pending.Request;
        if (pending.StructuralCompanion && pending.ParentNodeId is not null)
        {
            MutableNode parent = _nodes[pending.ParentNodeId.Value];
            string? wrapperPrefix = parent.WarehouseFileId is null
                ? null
                : LogicalPath.GetWrapperPrefix(
                    _request.Warehouse.GetById(parent.WarehouseFileId.Value).RelativePath,
                    parent.LogicalPath);
            if (!string.IsNullOrEmpty(wrapperPrefix))
            {
                request = request with { PreferredWrapperPrefix = wrapperPrefix };
                ResolutionResult? preferred = ResolveSameWrapper(request, wrapperPrefix);
                if (preferred is not null)
                    return preferred;
            }
        }

        return _request.Resolver.Resolve(request);
    }

    private ResolutionResult? ResolveSameWrapper(ResolutionRequest request, string wrapperPrefix)
    {
        string normalized;
        try
        {
            normalized = LogicalPath.NormalizeReference(request.RequestedPath);
        }
        catch (ArgumentException)
        {
            return null;
        }

        List<FileCandidate> all = _request.Warehouse.FindByComponentSuffix(normalized).ToList();
        List<FileCandidate> preferred = all.Where(candidate =>
                string.Equals(
                    LogicalPath.GetWrapperPrefix(candidate.RelativePath, normalized),
                    wrapperPrefix,
                    StringComparison.OrdinalIgnoreCase))
            .ToList();
        if (preferred.Count == 0)
            return null;

        FileCandidate selected = SelectNewest(normalized, preferred, "structural-same-generation");
        return new ResolutionResult(
            ResolutionStatus.Resolved,
            request,
            normalized,
            selected,
            "structural-same-generation",
            all);
    }

    private FileCandidate SelectNewest(string logicalPath, IReadOnlyList<FileCandidate> candidates, string rulePrefix)
    {
        DateTime newestTime = candidates.Max(candidate => candidate.LastWriteTimeUtc);
        List<FileCandidate> newest = candidates
            .Where(candidate => candidate.LastWriteTimeUtc == newestTime)
            .OrderBy(candidate => candidate.PhysicalPath, StringComparer.OrdinalIgnoreCase)
            .ThenBy(candidate => candidate.PhysicalPath, StringComparer.Ordinal)
            .ToList();
        FileCandidate selected = newest[0];
        bool conflict = false;
        Dictionary<string, string>? hashes = null;
        string rule = $"{rulePrefix}: newest LastWriteTimeUtc won ({newestTime:O}).";

        if (newest.Count > 1)
        {
            if (newest.Select(candidate => candidate.Length).Distinct().Count() != 1)
            {
                conflict = true;
                rule = $"{rulePrefix}: newest timestamps tied but lengths differed; stable path won.";
            }
            else
            {
                hashes = newest.ToDictionary(
                    candidate => candidate.PhysicalPath,
                    candidate => ComputeSha256(candidate.PhysicalPath),
                    StringComparer.OrdinalIgnoreCase);
                conflict = hashes.Values.Distinct(StringComparer.OrdinalIgnoreCase).Count() != 1;
                rule = conflict
                    ? $"{rulePrefix}: newest timestamps and lengths tied but SHA-256 differed; stable path won."
                    : $"{rulePrefix}: newest tied candidates were byte-identical; stable path won.";
            }
        }

        if (candidates.Count > 1)
        {
            _request.Diagnostics.DuplicateDecisions.Add(new DuplicateDecision(
                logicalPath,
                selected.PhysicalPath,
                rule,
                conflict,
                candidates.Select(candidate => candidate.PhysicalPath).ToArray(),
                hashes));
        }

        return selected;
    }

    private void ExpandTemplateRequest(PendingRequest pending)
    {
        string normalized;
        try
        {
            normalized = LogicalPath.NormalizeReference(pending.Request.RequestedPath);
        }
        catch (ArgumentException exception)
        {
            AddTemplateFailure(pending, "invalid-path", exception.Message);
            return;
        }

        string expression = "^" + Regex.Escape(normalized).Replace("%d", @"\d+", StringComparison.Ordinal) + "$";
        var regex = new Regex(expression, RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
        string[] matches = _request.Warehouse.Files
            .Select(file => file.CanonicalLogicalPath ?? LogicalPath.FindCanonicalClientSuffix(file.RelativePath))
            .Where(path => path is not null && regex.IsMatch(path))
            .Cast<string>()
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .OrderBy(path => path, StringComparer.OrdinalIgnoreCase)
            .ThenBy(path => path, StringComparer.Ordinal)
            .ToArray();

        if (matches.Length == 0)
        {
            AddTemplateFailure(
                pending,
                "template-no-match",
                "No canonical warehouse logical path matched the anchored numeric filename template.");
            return;
        }

        foreach (string match in matches)
        {
            var expanded = pending.Request with
            {
                RequestedPath = match,
                DependencyKind = "dbc-liquid-texture-template-match",
                Locator = $"{pending.Request.Locator}; template {normalized}",
                AllowUniqueBasenameFallback = false
            };
            _pendingRequests.Enqueue(new PendingRequest(pending.ParentNodeId, expanded, pending.RootId));
        }
    }

    private void AddTemplateFailure(PendingRequest pending, string method, string detail)
    {
        string key = EdgeKey(pending.ParentNodeId, pending.Request, pending.StructuralCompanion);
        if (_edgeByKey.TryGetValue(key, out int existing))
        {
            _edges[existing].RootIds.Add(pending.RootId);
            return;
        }

        var edge = new MutableEdge(
            _edges.Count,
            pending.ParentNodeId,
            null,
            pending.Request,
            ResolutionStatus.Missing,
            method,
            detail,
            pending.StructuralCompanion,
            []);
        edge.RootIds.Add(pending.RootId);
        _edges.Add(edge);
        _edgeByKey.Add(key, edge.Id);
        LinkEdge(edge);
    }

    private void ExpandNode(int nodeId, int rootId)
    {
        if (!_chains.TryGetValue((nodeId, rootId), out MutableChain? chain))
            return;
        int chainLength = chain.EdgeIds.Count;
        if (_expandedChainLengths.TryGetValue((nodeId, rootId), out int priorLength) && priorLength <= chainLength)
            return;
        _expandedChainLengths[(nodeId, rootId)] = chainLength;

        MutableNode node = _nodes[nodeId];
        IReadOnlyList<DependencyReference> dependencies = GetDependencies(node);
        foreach (DependencyReference dependency in dependencies
                     .OrderBy(item => item.RequestedPath, StringComparer.OrdinalIgnoreCase)
                     .ThenBy(item => item.RequestedPath, StringComparer.Ordinal)
                     .ThenBy(item => item.Kind, StringComparer.Ordinal)
                     .ThenBy(item => item.Locator, StringComparer.Ordinal))
        {
            var request = new ResolutionRequest(
                dependency.RequestedPath,
                dependency.Kind,
                $"{dependency.Kind} required by {node.LogicalPath}",
                dependency.Locator,
                dependency.Confidence,
                node.LogicalPath,
                AllowUniqueBasenameFallback: true);
            _pendingRequests.Enqueue(new PendingRequest(
                nodeId,
                request,
                rootId,
                dependency.StructuralCompanion));
        }
    }

    private IReadOnlyList<DependencyReference> GetDependencies(MutableNode node)
    {
        if (_dependenciesByNode.TryGetValue(node.Id, out IReadOnlyList<DependencyReference>? cached))
            return cached;

        var dependencies = new List<DependencyReference>();
        string extension = Path.GetExtension(node.LogicalPath);
        if (DependencyBearingExtensions.Contains(extension))
        {
            try
            {
                var info = new FileInfo(node.SourcePhysicalPath);
                if (info.Length > int.MaxValue)
                {
                    _formatDiagnostics.Add(new GraphFormatDiagnostic(
                        node.Id,
                        node.LogicalPath,
                        node.SourcePhysicalPath,
                        "invalid-file-size",
                        "Dependency-bearing file exceeds the supported in-memory parser size.",
                        null));
                }
                else
                {
                    byte[] data = File.ReadAllBytes(node.SourcePhysicalPath);
                    IReadOnlySet<WorldTile>? activeTiles = ActiveTiles(node.LogicalPath);
                    FormatParseResult parsed = FormatParsers.Parse(node.LogicalPath, data, activeTiles);
                    dependencies.AddRange(parsed.Dependencies);
                    foreach (FormatDiagnostic diagnostic in parsed.Diagnostics)
                    {
                        _formatDiagnostics.Add(new GraphFormatDiagnostic(
                            node.Id,
                            node.LogicalPath,
                            node.SourcePhysicalPath,
                            diagnostic.Kind,
                            diagnostic.Detail,
                            diagnostic.Offset));
                    }
                }
            }
            catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
            {
                _formatDiagnostics.Add(new GraphFormatDiagnostic(
                    node.Id,
                    node.LogicalPath,
                    node.SourcePhysicalPath,
                    "read-failure",
                    exception.Message,
                    null));
            }
        }

        cached = dependencies;
        _dependenciesByNode.Add(node.Id, cached);
        return cached;
    }

    private IReadOnlySet<WorldTile>? ActiveTiles(string logicalPath)
    {
        if (!_mapsByWdt.TryGetValue(NormalizeForLookup(logicalPath), out IReadOnlyList<MapDecision>? decisions))
            return null;
        HashSet<WorldTile> activeTiles = decisions
            .SelectMany(decision => decision.Tiles)
            .Select(tile => new WorldTile(tile.X, tile.Y))
            .ToHashSet();
        // Root-only map evidence proves the WDT is relevant but supplies no
        // authoritative tile filter. Let the WDT MAIN flags drive closure.
        return activeTiles.Count == 0 ? null : activeTiles;
    }

    private void EnqueueMapFallbacksForUnresolvedWdt(MutableEdge edge, int rootId)
    {
        if (!_mapsByWdt.TryGetValue(NormalizeForLookup(edge.RequestedPath), out IReadOnlyList<MapDecision>? decisions))
            return;

        foreach (MapDecision decision in decisions)
        {
            foreach (DbcMapTile tile in decision.Tiles.OrderBy(tile => tile.X).ThenBy(tile => tile.Y))
            {
                string adt = $"World\\Maps\\{decision.InternalName}\\{decision.InternalName}_{tile.X}_{tile.Y}.adt";
                var request = new ResolutionRequest(
                    adt,
                    "authoritative map tile fallback",
                    $"Map {decision.MapId} tile remains required even though its WDT did not resolve",
                    $"authoritative {tile.Evidence} tile ({tile.X},{tile.Y})",
                    EvidenceConfidence.Authoritative,
                    AllowUniqueBasenameFallback: false);
                _pendingRequests.Enqueue(new PendingRequest(null, request, rootId, StructuralCompanion: true));
            }
        }
    }

    private void AttachRootToExistingEdge(MutableEdge edge, int rootId)
    {
        edge.RootIds.Add(rootId);
        if (edge.ChildNodeId is not null)
            AttachChain(edge.ChildNodeId.Value, rootId, edge.Id, edge.ParentNodeId);
        else
            EnqueueMapFallbacksForUnresolvedWdt(edge, rootId);
    }

    private void AttachChain(int nodeId, int rootId, int edgeId, int? parentNodeId)
    {
        MutableChain? candidate;
        if (parentNodeId is null)
        {
            string rootPath = _roots[rootId].LogicalPath;
            var paths = new List<string>();
            if (!rootPath.Equals(_nodes[nodeId].LogicalPath, StringComparison.OrdinalIgnoreCase))
                paths.Add(rootPath);
            paths.Add(_nodes[nodeId].LogicalPath);
            candidate = new MutableChain([edgeId], paths);
        }
        else if (_chains.TryGetValue((parentNodeId.Value, rootId), out MutableChain? parentChain))
        {
            candidate = new MutableChain(
                [.. parentChain.EdgeIds, edgeId],
                [.. parentChain.LogicalPaths, _nodes[nodeId].LogicalPath]);
        }
        else
        {
            return;
        }

        if (_chains.TryGetValue((nodeId, rootId), out MutableChain? existing) &&
            !IsBetter(candidate, existing))
        {
            return;
        }

        _chains[(nodeId, rootId)] = candidate;
        _nodes[nodeId].RootIds.Add(rootId);
        _pendingExpansions.Enqueue((nodeId, rootId));
    }

    private static bool IsBetter(MutableChain candidate, MutableChain existing)
    {
        if (candidate.EdgeIds.Count != existing.EdgeIds.Count)
            return candidate.EdgeIds.Count < existing.EdgeIds.Count;
        string candidateKey = string.Join("/", candidate.EdgeIds.Select(value => value.ToString("D10")));
        string existingKey = string.Join("/", existing.EdgeIds.Select(value => value.ToString("D10")));
        return StringComparer.Ordinal.Compare(candidateKey, existingKey) < 0;
    }

    private int GetOrAddWarehouseNode(string logicalPath, FileCandidate source)
    {
        string normalized = LogicalPath.NormalizeReference(logicalPath);
        if (_nodeByLogicalPath.TryGetValue(normalized, out int existing))
            return existing;

        SourceFingerprint fingerprint = _request.Warehouse.GetCurrentFingerprint(source);
        var node = new MutableNode(
            _nodes.Count,
            normalized,
            source.PhysicalPath,
            fingerprint,
            false,
            source.Id);
        _nodes.Add(node);
        _nodeByLogicalPath.Add(normalized, node.Id);
        return node.Id;
    }

    private void AddDirectNode(
        string logicalPath,
        string physicalPath,
        SourceFingerprint fingerprint,
        int rootId)
    {
        string normalized = LogicalPath.NormalizeReference(logicalPath, translateMdx: false);
        if (_nodeByLogicalPath.TryGetValue(normalized, out int existing))
        {
            MutableNode existingNode = _nodes[existing];
            if (!PathEquals(existingNode.SourcePhysicalPath, physicalPath))
            {
                throw new InvalidDataException(
                    $"Authoritative source collision for logical path '{normalized}': " +
                    $"'{existingNode.SourcePhysicalPath}' and '{physicalPath}'.");
            }
            existingNode.RootIds.Add(rootId);
            _chains[(existing, rootId)] = new MutableChain([], [normalized]);
            return;
        }

        var node = new MutableNode(
            _nodes.Count,
            normalized,
            physicalPath,
            fingerprint,
            true,
            null);
        node.RootIds.Add(rootId);
        _nodes.Add(node);
        _nodeByLogicalPath.Add(normalized, node.Id);
        _chains[(node.Id, rootId)] = new MutableChain([], [normalized]);
        _pendingExpansions.Enqueue((node.Id, rootId));
    }

    private int AddRoot(
        string kind,
        string locator,
        string logicalPath,
        string detail,
        EvidenceConfidence confidence)
    {
        int id = _roots.Count;
        _roots.Add(new MutableRoot(id, kind, locator, logicalPath, detail, confidence));
        return id;
    }

    private void LinkEdge(MutableEdge edge)
    {
        if (edge.ParentNodeId is not null)
            _nodes[edge.ParentNodeId.Value].OutgoingEdgeIds.Add(edge.Id);
        if (edge.ChildNodeId is not null)
            _nodes[edge.ChildNodeId.Value].IncomingEdgeIds.Add(edge.Id);
    }

    private RebuildPlan Freeze()
    {
        RebuildNode[] nodes = _nodes.Select(node => new RebuildNode(
            node.Id,
            node.LogicalPath,
            node.SourcePhysicalPath,
            node.SourceFingerprint,
            node.IsAuthoritative,
            node.WarehouseFileId,
            node.RootIds.Order().ToArray(),
            node.IncomingEdgeIds.Order().ToArray(),
            node.OutgoingEdgeIds.Order().ToArray())).ToArray();

        RebuildEdge[] edges = _edges.Select(edge => new RebuildEdge(
            edge.Id,
            edge.ParentNodeId,
            edge.ChildNodeId,
            edge.RequestedPath,
            edge.DependencyKind,
            edge.Reason,
            edge.Locator,
            edge.Confidence,
            edge.StructuralCompanion,
            edge.RootIds.Order().ToArray(),
            edge.Status,
            edge.Method,
            edge.Detail)).ToArray();

        UnresolvedDependency[] unresolved = _edges
            .Where(edge => edge.ChildNodeId is null)
            .Select(edge => new UnresolvedDependency(
                edge.Id,
                edge.ParentNodeId,
                edge.RequestedPath,
                edge.DependencyKind,
                edge.Reason,
                edge.Locator,
                edge.Confidence,
                edge.Status,
                edge.Method,
                edge.Detail,
                edge.RootIds.Order().ToArray(),
                edge.CandidatePhysicalPaths))
            .ToArray();

        DependencyChain[] chains = _chains
            .OrderBy(pair => pair.Key.NodeId)
            .ThenBy(pair => pair.Key.RootId)
            .Select(pair => new DependencyChain(
                pair.Key.NodeId,
                pair.Key.RootId,
                pair.Value.EdgeIds.ToArray(),
                pair.Value.LogicalPaths.ToArray()))
            .ToArray();

        string[] warnings = _request.Diagnostics.Warnings
            .Concat(_warnings)
            .Distinct(StringComparer.Ordinal)
            .Order(StringComparer.Ordinal)
            .ToArray();
        int[] selectedIds = _nodes
            .Where(node => node.WarehouseFileId is not null)
            .Select(node => node.WarehouseFileId!.Value)
            .Distinct()
            .Order()
            .ToArray();

        return new RebuildPlan(
            nodes,
            edges,
            _roots.Select(root => root.Freeze()).ToArray(),
            chains,
            unresolved.Where(item => item.Status is ResolutionStatus.Missing or ResolutionStatus.Invalid).ToArray(),
            unresolved.Where(item => item.Status == ResolutionStatus.Ambiguous).ToArray(),
            _request.DbcRoots.MapDecisions.ToArray(),
            _formatDiagnostics.ToArray(),
            _request.DbcRoots.Diagnostics.ToArray(),
            _request.Diagnostics.CatalogIssues.ToArray(),
            _request.Diagnostics.DuplicateDecisions.ToArray(),
            warnings,
            _request.Warehouse.RootPath,
            _request.Warehouse.Files.ToArray(),
            selectedIds);
    }

    private void ReportProgress()
    {
        if (_progress is null || _progressTimer.ElapsedMilliseconds < 1000)
            return;
        _progress(
            $"Resolving dependency closure... {_nodes.Count:N0} assets, {_edges.Count:N0} edges, " +
            $"{_pendingRequests.Count + _pendingExpansions.Count:N0} queued.");
        _progressTimer.Restart();
    }

    private static bool IsPhysicalTopLevelCuratedPath(string path)
    {
        string normalized = path.Replace('/', '\\');
        int separator = normalized.IndexOf('\\');
        string root = separator < 0 ? normalized : normalized[..separator];
        return (root.Equals("Item", StringComparison.OrdinalIgnoreCase) ||
                root.Equals("Spells", StringComparison.OrdinalIgnoreCase)) &&
               CuratedRootExtensions.Contains(Path.GetExtension(normalized));
    }

    private static string EdgeKey(
        int? parentNodeId,
        ResolutionRequest request,
        bool structuralCompanion)
    {
        string requested = NormalizeForLookup(request.RequestedPath);
        return string.Join(
            '\u001f',
            parentNodeId?.ToString() ?? "root",
            requested,
            request.DependencyKind,
            request.Reason,
            request.Locator,
            structuralCompanion.ToString());
    }

    private static string NormalizeForLookup(string path)
    {
        try
        {
            return LogicalPath.NormalizeReference(path).ToUpperInvariant();
        }
        catch (ArgumentException)
        {
            return path.Trim().Replace('/', '\\').ToUpperInvariant();
        }
    }

    private static string ComputeSha256(string path)
    {
        using FileStream stream = new(
            path,
            FileMode.Open,
            FileAccess.Read,
            FileShare.Read,
            1024 * 1024,
            FileOptions.SequentialScan);
        return Convert.ToHexString(SHA256.HashData(stream));
    }

    private static bool PathEquals(string left, string right) =>
        string.Equals(Path.GetFullPath(left), Path.GetFullPath(right), PathComparison);

    private static StringComparison PathComparison => OperatingSystem.IsWindows()
        ? StringComparison.OrdinalIgnoreCase
        : StringComparison.Ordinal;

    private sealed record PendingRequest(
        int? ParentNodeId,
        ResolutionRequest Request,
        int RootId,
        bool StructuralCompanion = false);

    private sealed record MutableRoot(
        int Id,
        string Kind,
        string Locator,
        string LogicalPath,
        string Detail,
        EvidenceConfidence Confidence)
    {
        public RebuildRoot Freeze() => new(Id, Kind, Locator, LogicalPath, Detail, Confidence);
    }

    private sealed class MutableNode
    {
        public MutableNode(
            int id,
            string logicalPath,
            string sourcePhysicalPath,
            SourceFingerprint sourceFingerprint,
            bool isAuthoritative,
            int? warehouseFileId)
        {
            Id = id;
            LogicalPath = logicalPath;
            SourcePhysicalPath = sourcePhysicalPath;
            SourceFingerprint = sourceFingerprint;
            IsAuthoritative = isAuthoritative;
            WarehouseFileId = warehouseFileId;
        }

        public int Id { get; }
        public string LogicalPath { get; }
        public string SourcePhysicalPath { get; }
        public SourceFingerprint SourceFingerprint { get; }
        public bool IsAuthoritative { get; }
        public int? WarehouseFileId { get; }
        public HashSet<int> RootIds { get; } = [];
        public HashSet<int> IncomingEdgeIds { get; } = [];
        public HashSet<int> OutgoingEdgeIds { get; } = [];
    }

    private sealed class MutableEdge
    {
        public MutableEdge(
            int id,
            int? parentNodeId,
            int? childNodeId,
            ResolutionRequest request,
            ResolutionStatus status,
            string method,
            string? detail,
            bool structuralCompanion,
            IReadOnlyList<string> candidatePhysicalPaths)
        {
            Id = id;
            ParentNodeId = parentNodeId;
            ChildNodeId = childNodeId;
            RequestedPath = request.RequestedPath;
            DependencyKind = request.DependencyKind;
            Reason = request.Reason;
            Locator = request.Locator;
            Confidence = request.Confidence;
            StructuralCompanion = structuralCompanion;
            Status = status;
            Method = method;
            Detail = detail;
            CandidatePhysicalPaths = candidatePhysicalPaths;
        }

        public int Id { get; }
        public int? ParentNodeId { get; }
        public int? ChildNodeId { get; }
        public string RequestedPath { get; }
        public string DependencyKind { get; }
        public string Reason { get; }
        public string Locator { get; }
        public EvidenceConfidence Confidence { get; }
        public bool StructuralCompanion { get; }
        public ResolutionStatus Status { get; }
        public string Method { get; }
        public string? Detail { get; }
        public IReadOnlyList<string> CandidatePhysicalPaths { get; }
        public HashSet<int> RootIds { get; } = [];
    }

    private sealed record MutableChain(List<int> EdgeIds, List<string> LogicalPaths);
}
