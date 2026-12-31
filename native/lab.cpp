

#define API extern "C" __declspec(dllexport)
constexpr int MiB = 1 << 20;
API int hash_workers(int cpus) {
    return cpus < 4 ? 1 : cpus < 8 ? 2 : cpus < 16 ? 4 : 8;
}

API int write_window(int current, long long rate, long long queued, int stalled) {
    if (queued > current && stalled > 0) return current;
    int target = MiB;
    while (target < 16 * MiB && target < rate / 25) target *= 2;
    if (target > current) return current * 2;
    if (target < current && rate / 25 < current * 3 / 8 && queued < current / 4)
        return current / 2;
    return current;
}

