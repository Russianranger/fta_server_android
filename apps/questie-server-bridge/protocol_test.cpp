#include "QuestieBridgeProtocol.h"
#include <cassert>
#include <iostream>

int main()
{
    using namespace QuestieBridge;
    Request request;
    assert(ParseRequest("1:123:4:Q:12757:0", request));
    assert(request.Id == 12757 && request.Kind == 'Q' && request.Nonce == 123);
    for (std::string bad : {"", "1:1:1:X:1:0", "1:0:1:H:0:0", "1:1:1:Q:-1:0",
        "1:1:1:Q:1:0:1", "1:1:1:QQ:1:0", "1:4294967296:1:H:0:0", "2:1:1:H:0:0"})
        assert(!ParseRequest(bad, request));
    assert(ParseRequest("1:123:4:Q:12757:0", request));
    Writer writer;
    writer.Table();
    writer.Text("text", "^~\n\r\t\x1e\x7f" " Café 世界");
    writer.Field("raceMask", 2147483648LL);
    writer.Field("negative", -42000);
    writer.String("fraction"); writer.Real(12.345678);
    writer.String("empty"); writer.Table(); writer.End();
    writer.String("yes"); writer.Boolean(true);
    writer.String("no"); writer.Boolean(false);
    writer.String("nul"); writer.String(std::string("a\0b", 3));
    writer.End();
    auto data = writer.Finish();
    auto chunks = Pack(request, std::string(20000, 'x'));
    assert(chunks.size() == 112);
    for (auto const& chunk : chunks)
        assert(chunk.size() + Prefix.size() + 1 <= 255);
    bool threw = false;
    try { Pack(request, std::string(MaxPayload + 1, 'x')); }
    catch (std::length_error const&) { threw = true; }
    assert(threw);
    std::cout << data;
}
