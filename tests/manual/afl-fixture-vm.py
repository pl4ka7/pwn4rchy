#!/usr/bin/env python3
"""Run AFL++ briefly against an innocuous, locally generated instrumented target."""
import os
from pathlib import Path
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
with tempfile.TemporaryDirectory(prefix='pwn-afl-fixture-') as tmp:
    root = Path(tmp)
    source = root / 'fixture.c'
    target = root / 'fixture'
    source.write_text('''#include <unistd.h>
int main(void) {
    char buf[64];
    ssize_t n = read(0, buf, sizeof buf);
    if (n > 2 && buf[0] == 'C' && buf[1] == 'A' && buf[2] == 'T') return 0;
    return 0;
}
''')
    seed_dir = root / 'seed'
    seed_dir.mkdir()
    (seed_dir / 'input').write_text('DOG\n')
    env = {**os.environ, 'LC_ALL':'C', 'AFL_NO_UI':'1', 'AFL_SKIP_CPUFREQ':'1',
           'AFL_NO_AFFINITY':'1', 'AFL_I_DONT_CARE_ABOUT_MISSING_CRASHES':'1',
           'AFL_LLVM_INSTRUMENT':'NATIVE'}
    build = subprocess.run(['/usr/bin/afl-cc', str(source), '-o', str(target)], env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    print('BUILD_EXIT', build.returncode, flush=True)
    print(build.stdout, build.stderr, sep='', flush=True)
    if build.returncode:
        raise SystemExit(build.returncode)
    out = root / 'out'
    args = [pwn, 'launch', 'afl', '--', '-i', str(seed_dir), '-o', str(out), '-V', '3', '--', str(target)]
    try:
        fuzz = subprocess.run(args, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, start_new_session=True)
    except subprocess.TimeoutExpired as e:
        print('FUZZ_TIMEOUT', e, flush=True)
        raise SystemExit(1)
    print('FUZZ_EXIT', fuzz.returncode, flush=True)
    print('FUZZ_OUTPUT_BEGIN\n' + (fuzz.stdout + fuzz.stderr)[-5000:] + '\nFUZZ_OUTPUT_END', flush=True)
    stats_file = out / 'default/fuzzer_stats'
    stats = {}
    if stats_file.exists():
        for line in stats_file.read_text().splitlines():
            if ':' in line:
                key, value = line.split(':', 1)
                if key.strip() in {'execs_done', 'saved_crashes', 'saved_hangs'}:
                    stats[key.strip()] = value.strip()
    print('FUZZ_STATS', stats, flush=True)
    success = fuzz.returncode == 0 and int(stats.get('execs_done', '0')) > 0
    print('AFL_LOCAL_FIXTURE_OK', success, flush=True)
    raise SystemExit(0 if success else 1)
