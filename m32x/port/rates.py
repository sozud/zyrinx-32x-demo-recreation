"""rates.py DIR SCENE...: prints the C lines for `known` in report.c: name, ares's pictures a second * 10 (rates.txt), where it begins on the tape * 100"""

import os, sys

here = os.path.dirname(os.path.abspath(__file__))
rate = dict(l.split() for l in open(here + "/rates.txt") if l.strip() and l[0] != "#")
print("#define KNOWN \\")
for s in sys.argv[2:]:
    begin = float(open(f"{sys.argv[1]}/{s}.times").readline())
    name = {"canyonp": "canyon"}.get(s, s).upper()[:9]
    print('    {"%s", %d, %d}, \\' % (name, round(float(rate.get(s, 0)) * 10), round(begin * 100)))
print()
