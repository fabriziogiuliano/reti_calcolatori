#!/usr/bin/env python
# Plot cwnd and RTT of one or more CSV files written by cwnd_probe.py (or cwnd_client.py):
# one image per quantity, and one image with the two plots one above the other.
# The channel and the queue are read from the name of the first file, as 06-chain-buffer.py writes it:
#   reno_q47_rtt40_link10.csv -> queue 47 packets, RTT 40 ms, link 10 Mbit/s
# Try: python plot_all.py reno_q47_rtt40_link10.csv
#      -> reno_q47_rtt40_link10_cwnd.png, ..._rtt.png, ..._all.png

import argparse
import csv
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")    # no window: only write the image files
import matplotlib.pyplot as plt

parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter)
parser.add_argument("files", nargs="+", help="CSV files, e.g. reno_q47_rtt40_link10.csv cubic_q20_rtt40_link10.csv")
parser.add_argument("--out", default="",
                    help="start of the image names: OUT_cwnd.png, OUT_rtt.png, OUT_all.png "
                         "(default: the name of the first CSV file)")
parser.add_argument("--link", type=float, default=0,
                    help="link capacity in Mbit/s (default: _link<L> in the file name)")
parser.add_argument("--rtt", type=float, default=0,
                    help="RTT in ms with the queue empty (default: _rtt<R> in the file name)")
parser.add_argument("--queue", type=int, default=0,
                    help="queue of the router in packets (default: _q<Q> in the file name)")
if len(sys.argv) == 1:     # no parameters: show the help
    parser.print_help()
    sys.exit()
args = parser.parse_args()

# channel and queue from the name of the first file, if not given as options
first = os.path.basename(args.files[0]).replace(".csv", "")
m = re.search(r"_link([0-9.]+)", first)
if args.link == 0 and m:
    args.link = float(m.group(1))
m = re.search(r"_rtt([0-9.]+)", first)
if args.rtt == 0 and m:
    args.rtt = float(m.group(1))
m = re.search(r"_q([0-9]+)", first)
if args.queue == 0 and m:
    args.queue = int(m.group(1))
print("link %g Mbit/s, RTT %g ms, queue %d packets (0 = unknown: no reference line)"
      % (args.link, args.rtt, args.queue))

out = args.out
if out == "":
    out = first

# read all the files
curves = []
for name in args.files:
    times = []
    cwnd = []
    rtt = []
    for row in csv.DictReader(open(name)):
        times.append(float(row["time"]))
        cwnd.append(int(row["cwnd"]))
        rtt.append(float(row["rtt"]))
    curves.append([name, times, cwnd, rtt])

# time 0 = the first sample of all the files (absolute time: clients started later appear later)
t0 = min(curve[1][0] for curve in curves)

# the three figures: two alone, and one with two plots (same time axis)
fig_cwnd, ax_cwnd = plt.subplots(figsize=(9, 4))
fig_rtt, ax_rtt = plt.subplots(figsize=(9, 4))
fig_all, (all_cwnd, all_rtt) = plt.subplots(2, 1, sharex=True, figsize=(9, 7))

styles = ["-", "--", ":", "-."]    # one line style per file, black and white
for i, curve in enumerate(curves):
    name, times, cwnd, rtt = curve
    label = os.path.basename(name).replace(".csv", "")
    t = [x - t0 for x in times]

    median_rtt = sorted(rtt)[len(rtt) // 2]
    print("%s: RTT min %.1f median %.1f max %.1f ms, cwnd max %d"
          % (label, min(rtt), median_rtt, max(rtt), max(cwnd)))

    # each curve goes in its own figure and in the figure with all
    for ax in (ax_cwnd, all_cwnd):
        ax.plot(t, cwnd, styles[i % 4], color="black", linewidth=1, label=label)
    for ax in (ax_rtt, all_rtt):
        ax.plot(t, rtt, styles[i % 4], color="black", linewidth=1, label=label)

# reference lines
# BDP = bandwidth x RTT, in segments: one segment takes 1066 bytes on the link
# (1000 data + 12 Timestamps + 20 TCP + 20 IP + 14 Ethernet)
if args.link > 0 and args.rtt > 0:
    bdp = args.link * 1e6 * args.rtt / 1000 / (1066 * 8)
    print("BDP = %g Mbit/s x %g ms = %.1f segments" % (args.link, args.rtt, bdp))
    for ax in (ax_cwnd, all_cwnd):
        ax.axhline(bdp, color="0.6", linewidth=1)
        ax.text(0.01, bdp, "BDP %.1f segments" % bdp, va="top", color="0.4",
                transform=ax.get_yaxis_transform())    # x in axes units, y in segments
        if args.queue > 0:
            ax.axhline(bdp + args.queue, color="0.6", linewidth=1, linestyle="--")
            ax.text(0.01, bdp + args.queue, "BDP + queue %d = %.1f segments" % (args.queue, bdp + args.queue),
                    va="bottom", color="0.4", transform=ax.get_yaxis_transform())
if args.rtt > 0:
    for ax in (ax_rtt, all_rtt):
        ax.axhline(args.rtt, color="0.6", linewidth=1)
        ax.text(0.01, args.rtt, "RTT %g ms (empty queue)" % args.rtt, va="bottom", color="0.4",
                transform=ax.get_yaxis_transform())

# axes and labels
for ax in (ax_cwnd, all_cwnd):
    ax.set_ylabel("cwnd (segments)")
for ax in (ax_rtt, all_rtt):
    ax.set_ylabel("RTT (ms)")
    ax.set_ylim(bottom=0)
for ax in (ax_cwnd, ax_rtt, all_rtt):    # in the figure with all: only the lowest plot
    ax.set_xlabel("time (s)")
for ax in (ax_cwnd, ax_rtt, all_cwnd, all_rtt):
    ax.grid(color="0.85")
    ax.legend(loc="lower right")

# save
for fig, name in ((fig_cwnd, "cwnd"), (fig_rtt, "rtt"), (fig_all, "all")):
    fig.tight_layout()
    fig.savefig("%s_%s.png" % (out, name), dpi=150)
    print("plot saved in %s_%s.png" % (out, name))
