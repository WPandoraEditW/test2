import ctypes
from ctypes import wintypes
import psutil
import os

# Константы
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400

kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
psapi = ctypes.WinDLL('psapi', use_last_error=True)

# Типы
class MODULEINFO(ctypes.Structure):
    _fields_ = [
        ("lpBaseOfDll", wintypes.LPVOID),
        ("SizeOfImage", wintypes.DWORD),
        ("EntryPoint",  wintypes.LPVOID),
    ]

# Сигнатуры
psapi.EnumProcessModules.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,          # HMODULE*
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
]
psapi.EnumProcessModules.restype = wintypes.BOOL

psapi.GetModuleInformation.argtypes = [
    wintypes.HANDLE,
    wintypes.HMODULE,
    ctypes.POINTER(MODULEINFO),
    wintypes.DWORD,
]
psapi.GetModuleInformation.restype = wintypes.BOOL

kernel32.ReadProcessMemory.argtypes = [
    wintypes.HANDLE,
    wintypes.LPCVOID,   # lpBaseAddress
    wintypes.LPVOID,    # lpBuffer
    ctypes.c_size_t,    # nSize
    ctypes.POINTER(ctypes.c_size_t),  # lpNumberOfBytesRead
]
kernel32.ReadProcessMemory.restype = wintypes.BOOL

def enable_debug_priv():
    advapi32 = ctypes.WinDLL('advapi32', use_last_error=True)
    class LUID(ctypes.Structure):
        _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]
    class LUID_AND_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Luid", LUID), ("Attributes", wintypes.DWORD)]
    class TOKEN_PRIVILEGES(ctypes.Structure):
        _fields_ = [("PrivilegeCount", wintypes.DWORD),
                     ("Privileges", LUID_AND_ATTRIBUTES * 1)]
    TOKEN_ADJUST_PRIVILEGES = 0x0020
    TOKEN_QUERY = 0x0008
    SE_PRIVILEGE_ENABLED = 0x2
    luid = LUID()
    advapi32.LookupPrivilegeValueW(None, "SeDebugPrivilege", ctypes.byref(luid))
    token = wintypes.HANDLE()
    advapi32.OpenProcessToken(kernel32.GetCurrentProcess(),
                              TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY,
                              ctypes.byref(token))
    tp = TOKEN_PRIVILEGES()
    tp.PrivilegeCount = 1
    tp.Privileges[0].Luid = luid
    tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED
    advapi32.AdjustTokenPrivileges(token, False, ctypes.byref(tp), 0, None, None)
    kernel32.CloseHandle(token)

def dump_process(pid, output_path):
    h_process = kernel32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
    if not h_process:
        raise Exception("Не удалось открыть процесс. Запустите от имени администратора.")

    # Массив указателей модулей
    module_array = (ctypes.c_void_p * 1024)()
    cb_needed = wintypes.DWORD(0)
    if not psapi.EnumProcessModules(h_process, module_array, ctypes.sizeof(module_array), ctypes.byref(cb_needed)):
        raise Exception("EnumProcessModules не удался")

    num_modules = cb_needed.value // ctypes.sizeof(ctypes.c_void_p)
    if num_modules == 0:
        raise Exception("Модули не найдены")

    h_main_module = module_array[0]

    mi = MODULEINFO()
    if not psapi.GetModuleInformation(h_process, h_main_module, ctypes.byref(mi), ctypes.sizeof(mi)):
        raise Exception("GetModuleInformation не удался")

    base_addr = mi.lpBaseOfDll  # уже int
    size = mi.SizeOfImage
    print(f"Базовый адрес: 0x{base_addr:016X}, размер образа: {size} байт")

    # Читаем память блоками
    PAGE_SIZE = 4096
    offset = 0
    with open(output_path, 'wb') as f:
        while offset < size:
            to_read = min(PAGE_SIZE * 256, size - offset)
            buf = ctypes.create_string_buffer(to_read)
            bytes_read = ctypes.c_size_t(0)
            addr = ctypes.c_void_p(base_addr + offset)
            if kernel32.ReadProcessMemory(h_process, addr, buf, to_read, ctypes.byref(bytes_read)):
                f.write(buf.raw[:bytes_read.value])
                offset += bytes_read.value
            else:
                print(f"Ошибка чтения на смещении 0x{offset:08X}, заполняем нулями")
                f.write(b'\x00' * to_read)
                offset += to_read

    kernel32.CloseHandle(h_process)
    print(f"Дамп сохранён в {output_path}")

if __name__ == "__main__":
    enable_debug_priv()

    target_process = "AOgame.exe"
    output_file = "client_dump.exe"

    for proc in psutil.process_iter(['pid', 'name']):
        if proc.info['name'] and proc.info['name'].lower() == target_process.lower():
            pid = proc.info['pid']
            print(f"Найден процесс {target_process} PID={pid}")
            dump_process(pid, output_file)
            break
    else:
        print(f"Процесс {target_process} не найден. Запустите игру и попробуйте снова.")