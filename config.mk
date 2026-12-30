# Where the other programs are, for all makefiles and tools here. Leave this file as it is: what is different on your computer goes into local.mk beside it,
# in lines such as  FURNACE = /somewhere/furnace  (git ignores that file), or into the environment. README.md says what needs which.
ROOT := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
-include $(ROOT)/local.mk
# with numpy, scipy and opencv for sound and tape (make python puts them into build/venv)
PYTHON    ?= $(or $(wildcard $(ROOT)/build/venv/bin/python),python3)
# the song's tracker and player, to make the soundtrack
FURNACE   ?= furnace
# for the ROM: gcc and binutils for the SH-2 and the 68000, everything up to the dash; and a folder with libraries they need, if they don't find them
SEGA_SH   ?= sh-elf-
SEGA_M68  ?= m68k-elf-
SEGA_LIBS ?=
# our ares, built as emu/README.md says
ARES_DIR  ?= $(ROOT)/build/ares
ARES      ?= $(ARES_DIR)/build/headless/Release/ares-headless
RUN_SEGA  := $(if $(SEGA_LIBS),DYLD_LIBRARY_PATH=$(SEGA_LIBS) LD_LIBRARY_PATH=$(SEGA_LIBS))
SH         = $(RUN_SEGA) $(SEGA_SH)
M68        = $(RUN_SEGA) $(SEGA_M68)
