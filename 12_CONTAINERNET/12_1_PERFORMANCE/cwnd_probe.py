#!/usr/bin/env python
# TCP client like cwnd_client.py, but it logs cwnd at EVERY ACK, not every 50 ms.
# Linux only, needs root (it uses the kernel tracepoint tcp:tcp_probe):
#   sudo "$CONDA_PREFIX/bin/python" cwnd_probe.py --cc reno --time 20 --out reno_probe.csv
#
# The kernel writes one line every time our socket receives an ACK, with cwnd, ssthresh
# and RTT at that moment: every change of cwnd is in the file (cwnd changes only when an
# ACK arrives, or at a timeout: that one shows at the next ACK).
# Same first columns as cwnd_client.py: plot_cwnd.py, plot_rtt.py and plot_thr.py draw it.
# One cwnd_probe.py at a time: the tracepoint and its output are shared by the whole machine.
# Try: python plot_cwnd.py reno_probe.csv

import argparse
import os
import re
import socket
import sys
import threading
import time

PORT = 12000


parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter)
parser.add_argument("--cc", default="cubic", help="congestion control, reno, cubic or bbr")
parser.add_argument("--time", type=float, default=20, help="seconds of sending")
parser.add_argument("--out", default="probe.csv", help="CSV file, one line per ACK")
parser.add_argument("--ip", default="127.0.0.1", help="IP address of tcp_server.py")
parser.add_argument("--mss", default=1000, help="MSS")

if len(sys.argv) == 1:     # no parameters: show the help
    parser.print_help()
    sys.exit()
args = parser.parse_args()

TRACE = "/sys/kernel/tracing"
EVENT = TRACE + "/events/tcp/tcp_probe"

MSS = int(args.mss)

# 1. The socket, as in cwnd_client.py; bind() to port 0 = the kernel chooses a free port:
#    we know it before connect(), so the tracepoint sees the connection from its first ACK
sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_CONGESTION, args.cc.encode())
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_MAXSEG, MSS + 12)    # +12: Timestamps option
sock.bind(("", 0))
my_port = sock.getsockname()[1]
print("congestion control: %s, local port: %d" % (args.cc, my_port))

# 2. The tracepoint, only for our socket (sport = the port of the socket, our own)
# Inside a Mininet host (mnexec) /sys is mounted again and tracefs is not there:
# mount it (only for this host, it is the same tracing of the kernel)
if not os.path.exists(TRACE + "/trace_clock"):
    os.system("mount -t tracefs nodev " + TRACE)
try:
    open(TRACE + "/trace_clock", "w").write("mono")    # the same clock as time.monotonic()
    open(TRACE + "/trace", "w").write("")              # empty the trace buffer
    open(EVENT + "/filter", "w").write("sport == %d" % my_port)
    open(EVENT + "/enable", "w").write("1")
except OSError as e:
    print("cannot use the tracepoint:", e)
    print("run it with sudo")
    sys.exit(1)

# trace time (seconds since boot) -> absolute time (Unix time), like cwnd_client.py
offset = time.time() - time.monotonic()

# 3. The connection
sock.connect((args.ip, PORT))

# 4. A thread reads the kernel lines while the main program sends
lines = []
pipe = open(TRACE + "/trace_pipe")    # each read waits until the kernel writes something


def read_trace():
    for text in pipe:
        lines.append(text)


threading.Thread(target=read_trace, daemon=True).start()

# 5. Send as fast as possible for --time seconds
sock.settimeout(0.01)    # send() waits at most this long: then we can print
data = b"x" * 65536
start = time.time()
next_print = start
try:
    while time.time() - start < args.time:
        try:
            sock.send(data)
        except socket.timeout:
            pass
        if time.time() >= next_print:
            next_print += 1
            print("%.0f s: %d ACKs recorded" % (time.time() - start, len(lines)))
except KeyboardInterrupt:
    pass
time.sleep(1)    # the last ACKs

# 6. Switch the tracepoint off again
open(EVENT + "/enable", "w").write("0")
open(EVENT + "/filter", "w").write("0")
open(TRACE + "/trace_clock", "w").write("local")
sock.close()

# 7. From the kernel lines to the CSV. Example of a line (on one line):
#   python-1234 [002] ..s1. 5123.456789: tcp_probe: family=AF_INET src=10.0.0.1:45678
#   dest=10.0.0.2:12000 mark=0x0 data_len=0 snd_nxt=0x5d2e1a3b snd_una=0x5d2d6f13 snd_cwnd=122
#   ssthresh=91 snd_wnd=65483 srtt=101234 rcv_wnd=65536 sock_cookie=3 skbaddr=... skaddr=...
pattern = re.compile(r" (\d+\.\d+): tcp_probe: .* snd_nxt=(\w+) snd_una=(\w+) snd_cwnd=(\d+) "
                     r"ssthresh=(\d+) snd_wnd=\d+ srtt=(\d+)")
out = open(args.out, "w")
out.write("time,cwnd,ssthresh,rtt,bytes,inflight,dupacks\n")
last_una = None
nbytes = 0
dupacks = 0
acks = 0
for text in lines:
    m = pattern.search(text)
    if m is None:
        continue
    t = float(m.group(1)) + offset
    snd_nxt = int(m.group(2), 16)
    snd_una = int(m.group(3), 16)    # first byte not yet acked
    cwnd = int(m.group(4))
    ssthresh = int(m.group(5))
    rtt = int(m.group(6)) / 1000     # smoothed RTT, us -> ms

    # the values are read BEFORE the kernel handles this ACK:
    # snd_una did not move since the previous ACK -> the previous ACK was a duplicate
    if last_una is not None:
        nbytes += (snd_una - last_una) & 0xffffffff    # bytes acked (the sequence wraps at 4 GB)
        if snd_una == last_una and snd_nxt != snd_una:
            dupacks += 1
    last_una = snd_una
    inflight = ((snd_nxt - snd_una) & 0xffffffff) // MSS    # segments sent, not yet acked

    # ssthresh: the kernel gives max(ssthresh, 3/4 cwnd) outside of Recovery
    if ssthresh > 100000:    # "infinite" before the first loss
        ssthresh = 0

    out.write("%.6f,%d,%d,%.1f,%d,%d,%d\n" % (t, cwnd, ssthresh, rtt, nbytes, inflight, dupacks))
    acks += 1
out.close()
print("%d ACKs saved in %s, %d duplicate" % (acks, args.out, dupacks))
