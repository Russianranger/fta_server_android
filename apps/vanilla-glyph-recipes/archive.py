"""Locale-aware StormLib archive merge with complete preserved-member verification."""
import ctypes as c
from common import sha

LIB = c.WinDLL(r'G:\WoW Stuff\Tools-master\WDBXEditor\x64\StormLib.dll', use_last_error=True)
LIB.SFileOpenArchive.argtypes = [c.c_wchar_p, c.c_uint32, c.c_uint32, c.POINTER(c.c_void_p)]
LIB.SFileOpenFileEx.argtypes = [c.c_void_p, c.c_char_p, c.c_uint32, c.POINTER(c.c_void_p)]
LIB.SFileGetFileSize.argtypes = [c.c_void_p, c.POINTER(c.c_uint32)]
LIB.SFileGetFileSize.restype = c.c_uint32
LIB.SFileReadFile.argtypes = [c.c_void_p, c.c_void_p, c.c_uint32, c.POINTER(c.c_uint32), c.c_void_p]
LIB.SFileCloseFile.argtypes = [c.c_void_p]
LIB.SFileCloseArchive.argtypes = [c.c_void_p]
LIB.SFileHasFile.argtypes = [c.c_void_p, c.c_char_p]
LIB.SFileHasFile.restype = c.c_bool
LIB.SFileSetLocale.argtypes = [c.c_uint32]
LIB.SFileSetLocale.restype = c.c_uint32
LIB.SFileAddFileEx.argtypes = [c.c_void_p, c.c_wchar_p, c.c_char_p, c.c_uint32, c.c_uint32, c.c_uint32]
for name in ('SFileOpenArchive', 'SFileOpenFileEx', 'SFileReadFile', 'SFileCloseFile',
             'SFileCloseArchive', 'SFileAddFileEx'):
    getattr(LIB, name).restype = c.c_bool


class FindData(c.Structure):
    _fields_ = [('name', c.c_char * 260), ('plain', c.c_char_p)] + [
        (key, c.c_uint32) for key in ('hash', 'block', 'size', 'flags', 'compressed', 'low', 'high', 'locale')]


LIB.SFileFindFirstFile.argtypes = [c.c_void_p, c.c_char_p, c.POINTER(FindData), c.c_char_p]
LIB.SFileFindFirstFile.restype = c.c_void_p
LIB.SFileFindNextFile.argtypes = [c.c_void_p, c.POINTER(FindData)]
LIB.SFileFindNextFile.restype = c.c_bool
LIB.SFileFindClose.argtypes = [c.c_void_p]


class Archive:
    def __init__(self, path, writable=False):
        self.handle = c.c_void_p()
        if not LIB.SFileOpenArchive(str(path), 0, 0 if writable else 0x100, c.byref(self.handle)):
            raise OSError(c.get_last_error(), str(path))

    def has(self, member):
        return LIB.SFileHasFile(self.handle, member.encode())

    def read(self, member, locale=0):
        previous = LIB.SFileSetLocale(locale)
        handle = c.c_void_p()
        try:
            if not LIB.SFileOpenFileEx(self.handle, member.encode(), 0, c.byref(handle)):
                raise OSError(c.get_last_error(), member)
            high, count = c.c_uint32(), c.c_uint32()
            size = LIB.SFileGetFileSize(handle, c.byref(high))
            assert high.value == 0 and size != 0xffffffff
            buf = c.create_string_buffer(size)
            if size and not LIB.SFileReadFile(handle, buf, size, c.byref(count), None):
                raise OSError(c.get_last_error(), member)
            assert count.value == size
            return buf.raw
        finally:
            if handle:
                LIB.SFileCloseFile(handle)
            LIB.SFileSetLocale(previous)

    def inventory(self):
        found = FindData()
        handle = LIB.SFileFindFirstFile(self.handle, b'*', c.byref(found), None)
        assert handle
        result = {}
        try:
            while True:
                name = found.name.decode('utf-8')
                key = name.lower() + ':' + str(found.locale)
                assert key not in result
                result[key] = dict(name=name, locale=found.locale,
                                   sha256=sha(self.read(name, found.locale)), size=found.size)
                if not LIB.SFileFindNextFile(handle, c.byref(found)):
                    assert c.get_last_error() == 18
                    return result
        finally:
            LIB.SFileFindClose(handle)

    def add(self, member, path):
        previous = LIB.SFileSetLocale(0)
        try:
            if not LIB.SFileAddFileEx(self.handle, str(path), member.encode(), 0x80000200, 2, 2):
                raise OSError(c.get_last_error(), member)
        finally:
            LIB.SFileSetLocale(previous)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        assert LIB.SFileCloseArchive(self.handle)
