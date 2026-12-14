using System.Text.Json;

namespace Dinklepack.RebuildClient.Output;

internal sealed class JsonLineReportWriter : IDisposable
{
    private readonly FileStream _stream;

    public JsonLineReportWriter(string path)
    {
        _stream = new FileStream(
            path,
            FileMode.CreateNew,
            FileAccess.Write,
            FileShare.None,
            64 * 1024,
            FileOptions.SequentialScan);
    }

    public void WriteObject(Action<Utf8JsonWriter> write)
    {
        ArgumentNullException.ThrowIfNull(write);
        using (var writer = new Utf8JsonWriter(_stream, new JsonWriterOptions
               {
                   Indented = false,
                   SkipValidation = false
               }))
        {
            write(writer);
            writer.Flush();
        }
        _stream.WriteByte((byte)'\n');
    }

    public void Dispose() => _stream.Dispose();
}
