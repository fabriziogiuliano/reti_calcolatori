#!/usr/bin/env python
# Plot the cwnd of one or more CSV files written by cwnd_client.py

import argparse
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")    # no window: only write the image file
import matplotlib.pyplot as plt

parser = argparse.ArgumentParser(formatter_class=argparse.ArgumentDefaultsHelpFormatter)
parser.add_argument("files", nargs="+", help="CSV files, e.g. reno.csv cubic.csv")
parser.add_argument("--out", default="cwnd.png", help="image file (.png, .svg, .pdf)")
parser.add_argument("--link", type=float, default=0,
                    help="link capacity in Mbit/s: the RATE of emulate_channel.sh (with --delay: draws the BDP)")
parser.add_argument("--delay", type=float, default=0,
                    help="RTT of the empty cable in ms: the DELAY of emulate_channel.sh (with --link: draws the BDP)")
parser.add_argument("--queue", type=int, default=0,
                    help="queue of the router in packets: the QUEUE of emulate_channel.sh (with --link and --delay: draws BDP + queue)")
if len(sys.argv) == 1:     # no parameters: show the help
    parser.print_help()
    sys.exit()
args = parser.parse_args()

# read all the files
curves = []
for name in args.files:
    times = []
    cwnd = []
    for row in csv.DictReader(open(name)):
        times.append(float(row["time"]))
        cwnd.append(int(row["cwnd"]))
    curves.append([name, times, cwnd])

# time 0 = the first sample of all the files
t0 = min(curve[1][0] for curve in curves)

styles = ["-", "--", ":", "-."]    # one line style per file, black and white
plt.figure(figsize=(9, 4))
for i, curve in enumerate(curves):
    name = curve[0]
    t = [x - t0 for x in curve[1]]
    cwnd = curve[2]
    plt.plot(t, cwnd, styles[i % 4], color="black", linewidth=1, label=os.path.basename(name).replace(".csv", ""))

# BDP = bandwidth x RTT, in segments: one segment takes 1066 bytes on the link
# (1000 data + 12 Timestamps + 20 TCP + 20 IP + 14 Ethernet)
if args.link > 0 and args.delay > 0:
    bdp = args.link * 1e6 * args.delay / 1000 / (1066 * 8)
    plt.axhline(bdp, color="0.6", linewidth=1)
    plt.text(0.01, bdp, "BDP %.1f segments" % bdp, va="top", color="0.4",
             transform=plt.gca().get_yaxis_transform())    # x in axes units, y in segments
    print("BDP = %g Mbit/s x %g ms = %.1f segments" % (args.link, args.delay, bdp))
    if args.queue > 0:
        plt.axhline(bdp + args.queue, color="0.6", linewidth=1, linestyle="--")
        plt.text(0.01, bdp + args.queue, "BDP + queue %d = %.1f segments" % (args.queue, bdp + args.queue),
                 va="bottom", color="0.4", transform=plt.gca().get_yaxis_transform())
        print("BDP + queue = %.1f + %d = %.1f segments" % (bdp, args.queue, bdp + args.queue))

plt.xlabel("time (s)")
plt.ylabel("cwnd (segments)")
plt.grid(color="0.85")
plt.legend()
plt.tight_layout()
plt.savefig(args.out, dpi=150)
print("plot saved in", args.out)
