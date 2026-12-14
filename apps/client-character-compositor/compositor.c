/* Native helpers for the audited, fixed-base 12340 client. No DLL is loaded at runtime. */
typedef unsigned char Byte;
typedef unsigned short Word;
typedef unsigned int Dword;

typedef struct TextureInfo
{
    Word width;
    Word height;
    Byte mipCount;
    Byte alphaBits;
    Word flags;
} TextureInfo;

typedef struct Pair
{
    Dword x;
    Dword y;
} Pair;

typedef void (__cdecl* NativeUpscale)(void*, Byte**, Pair*, Pair*, Pair*, TextureInfo*);
typedef void (__cdecl* NativeDouble)(void*, Byte**, Pair*, Dword, Pair*, Pair*, TextureInfo*);
typedef Byte* (__cdecl* GetMip)(void*, Dword);
typedef Byte* (__cdecl* GetPalette)(void*);

__declspec(dllexport) char const ComponentDefault[] = "10";

static void __cdecl SetLayout(Dword level)
{
    Dword const* original = (Dword const*)0x00B6B928;
    Dword* scaled = (Dword*)0x00B6B888;
    Dword index;
    *(Dword*)0x00B6B4F4 = level;
    *(Dword*)0x00B6B5FC = 1U << level;
    for (index = 0; index < 40; ++index)
        scaled[index] = level > 9 ? original[index] << (level - 9) : original[index] >> (9 - level);
}

/* Replaces the unrolled rectangle calculation, preserving the initializer's registers. */
__declspec(dllexport) __declspec(naked) void LayoutThunk(void)
{
    __asm
    {
        pushad
        push eax
        call SetLayout
        add esp, 4
        popad
        mov ecx, 004F1D8Fh
        jmp ecx
    }
}

static Dword Alpha(Byte const* pixels, Dword pixelCount, Dword index, Dword bits)
{
    Byte const* alpha = pixels + pixelCount;
    if (bits == 8)
        return alpha[index];
    if (bits == 4)
        return ((alpha[index >> 1] >> ((index & 1) * 4)) & 15) * 17;
    if (bits == 1)
        return ((alpha[index >> 3] >> (index & 7)) & 1) * 255;
    return 255;
}

/* Generalize only the additional top mips that the stock two-times scaler cannot handle.
 * Interpolation uses the same pixel alignment and straight-alpha convention as that scaler.
 * Bounds are confined to the source section: filtering cannot bleed into an adjacent body part.
 */
static void ScaleTop(Byte const* pixels, Byte const* palette, TextureInfo const* info, Byte* destination,
    Dword stride, Pair origin, Pair extent, Dword sourceX, Dword sourceY, Dword shift)
{
    Dword const factor = 1U << shift;
    Dword const sourceWidth = extent.x >> shift;
    Dword const sourceHeight = extent.y >> shift;
    Dword y;
    for (y = 0; y < extent.y; ++y)
    {
        Dword const sy = y >> shift;
        Dword const nextY = sy + 1 < sourceHeight ? sy + 1 : sy;
        Dword const fy = y & (factor - 1);
        Byte* out = destination + (origin.y + y) * stride + origin.x * 4;
        Dword x;
        for (x = 0; x < extent.x; ++x, out += 4)
        {
            Dword const sx = x >> shift;
            Dword const nextX = sx + 1 < sourceWidth ? sx + 1 : sx;
            Dword const fx = x & (factor - 1);
            Dword indices[4];
            Dword weights[4];
            Dword color[3];
            Dword alpha = 0;
            Dword sample;
            Dword channel;
            indices[0] = (sourceY + sy) * info->width + sourceX + sx;
            indices[1] = (sourceY + sy) * info->width + sourceX + nextX;
            indices[2] = (sourceY + nextY) * info->width + sourceX + sx;
            indices[3] = (sourceY + nextY) * info->width + sourceX + nextX;
            weights[0] = (factor - fx) * (factor - fy);
            weights[1] = fx * (factor - fy);
            weights[2] = (factor - fx) * fy;
            weights[3] = fx * fy;
            color[0] = color[1] = color[2] = 0;
            for (sample = 0; sample < 4; ++sample)
            {
                Byte const* entry = palette + pixels[indices[sample]] * 4;
                alpha += Alpha(pixels, (Dword)info->width * info->height, indices[sample], info->alphaBits)
                    * weights[sample];
                for (channel = 0; channel < 3; ++channel)
                    color[channel] += entry[channel] * weights[sample];
            }
            alpha >>= shift * 2;
            for (channel = 0; channel < 3; ++channel)
            {
                Dword const value = color[channel] >> (shift * 2);
                out[channel] = (Byte)(info->alphaBits ?
                    (value * alpha + out[channel] * (255 - alpha)) >> 8 : value);
            }
            out[3] = 255;
        }
    }
}

__declspec(dllexport) void __cdecl Upscale(void* cache, Byte** mipmaps, Pair* destination,
    Pair* source, Pair* size, TextureInfo* info)
{
    Dword const edge = *(Dword const*)0x00B6B5FC;
    Dword const targetWidth = destination == source ? edge : size->x;
    Dword const targetHeight = destination == source ? edge : size->y;
    Dword shift = 0;
    Dword width = info->width;
    Dword mip = 0;
    Dword sourceX;
    Dword sourceY;
    Byte const* palette;
    Byte const* pixels;
    Pair origin;
    Pair sourceOrigin;
    Pair extent;
    NativeDouble doubleSize;

    /* The existing 128/256/512 modes and ordinary two-times scaling are byte-for-byte native. */
    if (edge != 1024 || width * 2 >= targetWidth)
    {
        ((NativeUpscale)0x004EF9D0)(cache, mipmaps, destination, source, size, info);
        return;
    }
    if (!width || !info->height || !info->mipCount)
        return;
    while (width < targetWidth && shift < 10)
    {
        width <<= 1;
        ++shift;
    }
    if (width != targetWidth || ((Dword)info->height << shift) != targetHeight)
        return;
    palette = ((GetPalette)0x004F2D40)(cache);
    pixels = ((GetMip)0x004F2D00)(cache, 0);
    if (!palette || !pixels)
        return;
    if (info->alphaBits == 0)
        doubleSize = (NativeDouble)0x004E89F0;
    else if (info->alphaBits == 1)
        doubleSize = (NativeDouble)0x004EC690;
    else if (info->alphaBits == 4)
        doubleSize = (NativeDouble)0x004ECC20;
    else if (info->alphaBits == 8)
        doubleSize = (NativeDouble)0x004ED200;
    else
        return;

    origin.x = destination->x;
    origin.y = destination->y;
    extent.x = size->x;
    extent.y = size->y;
    sourceX = source->x >> shift;
    sourceY = source->y >> shift;
    if (!(extent.x >> shift) || !(extent.y >> shift) ||
        sourceX + (extent.x >> shift) > info->width || sourceY + (extent.y >> shift) > info->height ||
        origin.x + extent.x > edge || origin.y + extent.y > edge)
        return;
    while (shift > 1)
    {
        ScaleTop(pixels, palette, info, mipmaps[mip], (edge >> mip) * 4,
            origin, extent, sourceX, sourceY, shift);
        origin.x >>= 1;
        origin.y >>= 1;
        extent.x >>= 1;
        extent.y >>= 1;
        --shift;
        ++mip;
    }
    sourceOrigin.x = sourceX * 2;
    sourceOrigin.y = sourceY * 2;
    /* This native routine also copies all remaining authored source mips. Local rectangles are
     * necessary because it mutates them while stepping down the mip chain. No shared state changes.
     */
    doubleSize(cache, mipmaps + mip, &origin, (edge >> mip) * 4, &sourceOrigin, &extent, info);
}
