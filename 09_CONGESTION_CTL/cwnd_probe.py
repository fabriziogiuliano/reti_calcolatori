#!/usr/bin/env python
# Detail of ONE TCP connection, ACK by ACK, from the kernel tracepoint tcp:tcp_probe.
# Linux only, needs root. Start it before cwnd_client.py, in another terminal:
#   sudo python cwnd_probe.py --port 0 --out probe.csv     (every client of tcp_server.py)
#   sudo python cwnd_probe.py --port 45678 --out probe.csv (only the client with local port 45678)
# cwnd_client.py prints its local port. The probe also works if the client is already running.
#
# The kernel writes one line every time the socket receives a packet (for the client: an ACK),
# with cwnd, ssthresh and RTT at that moment. Same first columns as cwnd_client.py,
# so plot_cwnd.py, plot_rtt.py and plot_thr.py draw this file as it is.
# Try: python plot_cwnd.py probe.csv cubic.csv     (detail vs one sample every 50 ms)

import argparse
import re
import sys
import time

SERVER_PORT = 12000
MSS = 1000

parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter)
parser.add_argument("--port", type=int, default=0,
                    help="local port of the client to follow (cwnd_client.py prints it), 0 = every client")
parser.add_argument("--time", type=float, default=30, help="seconds of recording (or stop with Ctrl+C)")
parser.add_argument("--out", default="probe.csv", help="CSV file, one line per ACK")
if len(sys.argv) == 1:     # no parameters: show the help
    parser.print_help()
    sys.exit()
args = parser.parse_args()

TRACE = "/sys/kernel/tracing"
EVENT = TRACE + "/events/tcp/tcp_probe"

# kernel filter: keep only the socket we want
# sport/dport are the ports of the socket: for the client, sport = its own port, dport = 12000
if args.port == 0:
    filt = "dport == %d" % SERVER_PORT
else:
    filt = "sport == %d" % args.port

try:
    open(TRACE + "/trace_clock", "w").write("mono")    # the same clock as time.monotonic()
    open(EVENT + "/filter", "w").write(filt)
    open(EVENT + "/enable", "w").write("1")
except OSError as e:
    print("cannot use the tracepoint:", e)
    print("run it with sudo; if %s is missing: sudo mount -t tracefs nodev %s" % (TRACE, TRACE))
    sys.exit(1)
print("recording tcp_probe with filter '%s' for %g s (Ctrl+C to stop)" % (filt, args.time))

# trace time (seconds since boot) -> absolute time (Unix time), like cwnd_client.py
offset = time.time() - time.monotonic()

# example of a line written by the kernel (on one line):
#   python-1234 [002] ..s1. 5123.456789: tcp_probe: family=AF_INET src=127.0.0.1:45678
#   dest=127.0.0.1:12000 mark=0x0 data_len=0 snd_nxt=0x5d2e1a3b snd_una=0x5d2d6f13 snd_cwnd=122
#   ssthresh=91 snd_wnd=65483 srtt=101234 rcv_wnd=65536 sock_cookie=3 skbaddr=... skaddr=...
pattern = re.compile(r" (\d+\.\d+): tcp_probe: .* snd_nxt=(\w+) snd_una=(\w+) snd_cwnd=(\d+) "
                     r"ssthresh=(\d+) snd_wnd=\d+ srtt=(\d+)")

out = open(args.out, "w")
out.write("time,cwnd,ssthresh,rtt,bytes,inflight,dupacks\n")
pipe = open(TRACE + "/trace_pipe")    # it waits until the kernel writes something
start = time.time()
next_print = start
lines = 0
last_una = None
nbytes = 0
dupacks = 0
try:
    for text in pipe:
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
        lines += 1

        # one line per second on the screen: the file gets thousands
        if time.time() >= next_print:
            next_print += 1
            print("%.0f s: %d ACKs, cwnd %d, ssthresh %d, rtt %.1f ms, dupacks %d"
                  % (time.time() - start, lines, cwnd, ssthresh, rtt, dupacks))
        if time.time() - start >= args.time:
            break
except KeyboardInterrupt:
    pass

# switch the tracepoint off again
open(EVENT + "/enable", "w").write("0")
open(EVENT + "/filter", "w").write("0")
open(TRACE + "/trace_clock", "w").write("local")
out.close()
print("%d ACKs saved in %s" % (lines, args.out))
