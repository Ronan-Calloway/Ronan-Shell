CC := gcc
CFLAGS := -Wall -Wextra -O2 -fPIC $(shell pkg-config --cflags libnautilus-extension-4)
LDFLAGS := -shared $(shell pkg-config --libs libnautilus-extension-4)
TARGET := build/libnautilus-ronan-power.so

.PHONY: all clean

all: $(TARGET)

$(TARGET): nautilus-ronan-power.c
	mkdir -p build
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

clean:
	rm -rf build

