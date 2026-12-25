/* Starfall Frontier.exe: starts the game with the Python that comes with it.
 *
 * It loads runtime\python313.dll and runs game\windows_start.py with it, in this process, so that Windows shows
 * the game's own name and icon. runtime\python313._pth tells Python to use nothing but these folders, whatever
 * else is installed. tools/build_windows.py compiles it.
 */
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <shellapi.h>
#include <stdlib.h>
#include <wchar.h>

#define TITLE L"Starfall Frontier"
#define ROOM 32768

typedef int (*py_main)(int, wchar_t **);

static int stop(const wchar_t *text) {
    MessageBoxW(NULL, text, TITLE, MB_ICONERROR | MB_OK);
    return 1;
}

int WINAPI WinMain(HINSTANCE self, HINSTANCE before, LPSTR line, int show) {
    static wchar_t folder[ROOM], library[ROOM + 64], script[ROOM + 64];
    DWORD length = GetModuleFileNameW(NULL, folder, ROOM);
    wchar_t *end = length && length < ROOM ? wcsrchr(folder, L'\\') : NULL;
    if (!end) return stop(L"Windows did not say where the game is.");
    *end = 0;
    swprintf(library, ROOM + 64, L"%ls\\runtime\\python313.dll", folder);
    swprintf(script, ROOM + 64, L"%ls\\game\\windows_start.py", folder);
    if (GetFileAttributesW(library) == INVALID_FILE_ATTRIBUTES || GetFileAttributesW(script) == INVALID_FILE_ATTRIBUTES)
        return stop(L"The game's files are missing.\n\nIf you opened the zip file and started the game from there: close it, right-click "
                    L"the zip file, choose \"Extract All\", and start the game from the new folder.");
    HMODULE python = LoadLibraryExW(library, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    py_main run = python ? (py_main)(void *)GetProcAddress(python, "Py_Main") : NULL;
    if (!run)
        return stop(L"The game's own Python could not be loaded.\n\nIt needs a 64-bit Windows 10 or 11. If you have that, "
                    L"extract the zip file again: a file may be damaged or removed by a virus scanner.");
    int count = 0;
    wchar_t **given = CommandLineToArgvW(GetCommandLineW(), &count);
    wchar_t **words = calloc(count + 8, sizeof(wchar_t *));
    if (!given || !words) return stop(L"There is not enough memory to start the game.");
    int n = 0;
    words[n++] = given[0];
    words[n++] = L"-B";                 /* The compiled files are there already. */
    words[n++] = L"-X";
    words[n++] = L"utf8";
    words[n++] = script;
    for (int i = 1; i < count; i++) words[n++] = given[i];
    return run(n, words);
}
