#include <windows.h>
#include <psapi.h>

void DumpClient() {
    HMODULE hModule = GetModuleHandle(NULL);
    MODULEINFO modInfo;
    GetModuleInformation(GetCurrentProcess(), hModule, &modInfo, sizeof(modInfo));

    HANDLE hFile = CreateFileA("client_dump.exe", GENERIC_WRITE, 0, NULL,
                               CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    if (hFile != INVALID_HANDLE_VALUE) {
        DWORD written;
        WriteFile(hFile, hModule, modInfo.SizeOfImage, &written, NULL);
        CloseHandle(hFile);
    }
}

BOOL APIENTRY DllMain(HMODULE hModule, DWORD ul_reason_for_call, LPVOID lpReserved) {
    if (ul_reason_for_call == DLL_PROCESS_ATTACH) {
        DumpClient();
    }
    return TRUE;
}