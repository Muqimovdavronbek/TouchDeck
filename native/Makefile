CC ?= gcc
CFLAGS ?= -O2 -Wall -Wextra -std=gnu11
TARGET = touchdeck-inputd

all: $(TARGET)

$(TARGET): touchdeck_inputd.c
	$(CC) $(CFLAGS) -o $(TARGET) touchdeck_inputd.c

clean:
	rm -f $(TARGET)

.PHONY: all clean
