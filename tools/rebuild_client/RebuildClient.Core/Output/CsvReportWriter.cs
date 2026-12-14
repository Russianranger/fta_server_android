using System.Globalization;
using System.Text;

namespace Dinklepack.RebuildClient.Output;

internal sealed class CsvReportWriter : IDisposable
{
    private readonly StreamWriter _writer;

    public CsvReportWriter(string path, params string[] columns)
    {
        ArgumentNullException.ThrowIfNull(columns);
        _writer = new StreamWriter(
            new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None, 64 * 1024,
                FileOptions.SequentialScan),
            new UTF8Encoding(encoderShouldEmitUTF8Identifier: false))
        {
            NewLine = "\n"
        };
        WriteRow(columns);
    }

    public void WriteRow(params object?[] values)
    {
        for (int index = 0; index < values.Length; ++index)
        {
            if (index != 0)
                _writer.Write(',');
            WriteField(Format(values[index]));
        }
        _writer.WriteLine();
    }

    public void Dispose() => _writer.Dispose();

    private void WriteField(string value)
    {
        bool quote = value.IndexOfAny([',', '"', '\r', '\n']) >= 0;
        if (!quote)
        {
            _writer.Write(value);
            return;
        }

        _writer.Write('"');
        foreach (char character in value)
        {
            if (character == '"')
                _writer.Write("\"\"");
            else
                _writer.Write(character);
        }
        _writer.Write('"');
    }

    private static string Format(object? value) => value switch
    {
        null => string.Empty,
        DateTime dateTime => dateTime.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture),
        DateTimeOffset dateTimeOffset => dateTimeOffset.ToUniversalTime().ToString("O", CultureInfo.InvariantCulture),
        float number => number.ToString("R", CultureInfo.InvariantCulture),
        double number => number.ToString("R", CultureInfo.InvariantCulture),
        decimal number => number.ToString(CultureInfo.InvariantCulture),
        IFormattable formattable => formattable.ToString(null, CultureInfo.InvariantCulture),
        _ => value.ToString() ?? string.Empty
    };
}
