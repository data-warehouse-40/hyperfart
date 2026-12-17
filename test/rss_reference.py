"""Record this child's peak RSS after touching 64 MiB of memory."""

import platform
import resource
import sys

memory = bytearray(64 * 1024 * 1024)
for offset in range(0, len(memory), 4096):
    memory[offset] = 1

rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
if platform.system() == 'Linux':
    rss *= 1024
elif platform.system() != 'Darwin':
    raise SystemExit('unsupported platform for RSS reference')
with open(sys.argv[1], 'w') as handle:
    handle.write(str(rss))
