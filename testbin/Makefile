CC := x86_64-w64-mingw32-gcc
CFLAGS := -O2

all: maze.exe

maze.exe: maze.c
	$(CC) $(CFLAGS) -o $@ $<

clean:
	rm -f *.exe
