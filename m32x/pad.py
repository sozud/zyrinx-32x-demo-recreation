"""pad.py ROM: fills it up to a whole number of 128 KB"""

import sys

b = open(sys.argv[1], "rb").read()
open(sys.argv[1], "wb").write(b + bytes(-len(b) % 0x20000))
