#include <windows.h>
#include <dbghelp.h>
#include <iostream>
#include <fstream>
#include <mutex>
#include <sstream>
#include <string>

#pragma comment(lib, "dbghelp.lib")

// ------------------------------
// Global trace file and mutex
// ------------------------------
static std::ofstream trace_file("function_trace.json", std::ios::out | std::ios::trunc);
static std::mutex trace_mutex;
static bool first_entry = true;

// ------------------------------
// Initialize symbols for this process
// ------------------------------
void init_symbols() {
    static bool initialized = false;
    if (!initialized) {
        SymInitialize(GetCurrentProcess(), NULL, TRUE);
        initialized = true;
    }
}

// ------------------------------
// Resolve function address to name
// ------------------------------
std::string resolve_function_name(void* addr) {
    init_symbols();

    DWORD64 address = (DWORD64)addr;
    char buffer[sizeof(SYMBOL_INFO) + 256] = {0};
    PSYMBOL_INFO symbol = (PSYMBOL_INFO)buffer;
    symbol->SizeOfStruct = sizeof(SYMBOL_INFO);
    symbol->MaxNameLen = 255;

    DWORD64 displacement = 0;
    if (SymFromAddr(GetCurrentProcess(), address, &displacement, symbol)) {
        return std::string(symbol->Name);
    } else {
        std::ostringstream oss;
        oss << "0x" << std::hex << address;
        return oss.str();
    }
}

// ------------------------------
// Write JSON safely
// ------------------------------
void write_trace_entry(const std::string& entry) {
    std::lock_guard<std::mutex> lock(trace_mutex);
    if (first_entry) {
        trace_file << "[\n";
        first_entry = false;
    } else {
        trace_file << ",\n";
    }
    trace_file << entry;
    trace_file.flush();
}

// ------------------------------
// Instrumentation hooks
// ------------------------------
extern "C" void __cyg_profile_func_enter(void* this_fn, void* call_site) {
    std::ostringstream oss;
    oss << "{"
        << "\"event\":\"call\","
        << "\"function\":\"" << resolve_function_name(this_fn) << "\","
        << "\"args\":null,"
        << "\"locals\":null,"
        << "\"globals\":null,"
        << "\"class\":null,"
        << "\"return_value\":null,"
        << "\"exception\":null"
        << "}";
    write_trace_entry(oss.str());
}

extern "C" void __cyg_profile_func_exit(void* this_fn, void* call_site) {
    std::ostringstream oss;
    oss << "{"
        << "\"event\":\"return\","
        << "\"function\":\"" << resolve_function_name(this_fn) << "\","
        << "\"args\":null,"
        << "\"locals\":null,"
        << "\"globals\":null,"
        << "\"class\":null,"
        << "\"return_value\":null,"
        << "\"exception\":null"
        << "}";
    write_trace_entry(oss.str());
}

// ------------------------------
// Destructor closes JSON array
// ------------------------------
struct TraceFileCloser {
    ~TraceFileCloser() {
        std::lock_guard<std::mutex> lock(trace_mutex);
        trace_file << "\n]\n";
        trace_file.close();
    }
};
static TraceFileCloser closer;

// ------------------------------
// Optional macros for manual tracing
// ------------------------------
#define TRACE_FUNC_BEGIN() write_trace_entry("{\"event\":\"call\",\"function\":\"" + std::string(__func__) + "\"}")
#define TRACE_FUNC_END() write_trace_entry("{\"event\":\"return\",\"function\":\"" + std::string(__func__) + "\"}")
