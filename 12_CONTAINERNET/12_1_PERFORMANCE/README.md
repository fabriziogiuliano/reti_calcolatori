# 12.1 Network performance: ping and iperf

Kurose & Ross: Ch. 1, Sec. 1.4 (delay, loss, throughput); Ch. 3, Sec. 3.7 (TCP congestion control); Ch. 4, Sec. 4.2 (buffers in the routers).

Small networks of hosts and switches, with links of known bandwidth and delay. You measure them with two tools: **ping** (delay and loss) and **iperf** (throughput). The switches are the ones that work on their own (`OVSBridge`, seen at the end of [12_0_INSTALL](../12_0_INSTALL)): here we do not look inside them. To change the network you **edit the scripts by hand**.

In the second part (steps 9–16) the same network runs the TCP client and server of [09_CONGESTION_CTL](../../09_CONGESTION_CTL/): you look at the congestion window over real links, at the **queue** of the bottleneck, and at how to emulate the buffer of a router correctly. Step 14 closes the reasoning: how big the buffer of a router must be, for Reno, Cubic and BBR; step 15 lists what goes wrong when the theory meets a real (emulated) network; step 16 moves to an ultra-high-speed link, 10 Gbit/s.

Containernet must be installed as in [12_0_INSTALL](../12_0_INSTALL).

## Background

| Quantity | What it is | Tool |
|---|---|---|
| **RTT** (round-trip time) | time for a packet to go and for the answer to come back | `ping` |
| **loss** | fraction of packets that never arrive | `ping`, `iperf -u` |
| **throughput** | bits per second actually delivered to the receiver | `iperf` |

- The **delay** of a link is paid once per direction, and the delays of links in cascade **add up**: with L links of 10 ms, the RTT is about **2 × L × 10 ms**, plus a little processing time of your machine.
- The **throughput** of a path is limited by its slowest link, the **bottleneck**: throughput ≈ min(bandwidth of the links), a bit less because of the headers.
- The **loss** of a `TCLink` applies to each direction: a ping is lost if the request *or* the reply is lost. With `loss=1` on one link, about 2%.

### iperf

**iperf** measures throughput. It is two programs talking to each other:

- the **server** waits for data and counts what arrives: `iperf -s`
- the **client** sends data to the server as fast as it can: `iperf -c <server IP>`

By default it uses **TCP**, on port 5001, for 10 seconds. The options used here:

| Option | Meaning |
|---|---|
| `-s` | server |
| `-c 10.0.0.2` | client, sending to `10.0.0.2` |
| `-i 1` | print a report every second |
| `-t 10` | send for 10 seconds |
| `-u` | UDP instead of TCP (on both server and client) |
| `-b 5M` | UDP only: send at 5 Mbit/s |
| `-p 5002` | use port 5002 instead of 5001 (on both server and client) |

These are the commands of **iperf 2** (`iperf --version`), not iperf3. If it is missing: `sudo apt install iperf`.

## Files

| File | Network |
|---|---|
| `01-chain.py` | `h1 – s1 – s2 – h2`, link `s1`–`s2` at 10 Mbit/s, 10 ms |
| `02-bottleneck.py` | four switches, links at 100, **10**, 100 Mbit/s |
| `03-two-senders.py` | `h1` and `h3` send to `h2` through the same 10 Mbit/s link |
| `04-chain-queue.py` | as `01-chain.py`, with a queue of 50 packets and TSO/GSO off |
| `05-chain-experiment.py` | delay on `h1`–`s1`, 10 Mbit/s and a queue of 10 on `s1`–`s2`; runs the TCP experiment by itself |
| `06-chain-buffer.py` | `h1 – s1 – s2 – h2` with a `BufferLink`: delay and buffer on the same link; the buffer is computed from the TCP you choose (step 14) |
| `07-high-speed.py` | `h1 – s1 – s2 – h2` with a `BufferLink` at **10 Gbit/s** and MTU 64000; iperf UDP and TCP, results on the screen (step 16) |
| `buffer_link.py` | the `BufferLink`: our extension of Mininet (step 13) |
| `cwnd_probe.py` | TCP client: logs `cwnd` and RTT at **every ACK** (kernel tracepoint `tcp_probe`, needs root) |
| `tcp_server.py` | TCP server: receives everything, prints the bytes received |
| `plot_all.py` | plots `cwnd` and RTT of the CSV files; link, RTT and queue are read from the file name |

In `01`–`04` only the links between switches are `TCLink`; the links of the hosts have no limits.

## Run

### 1. Start the network (terminal 1)

![Topology of 01-chain.py](img/chain.svg)

From this folder, `12_CONTAINERNET/12_1_PERFORMANCE`:

```bash
conda activate cn
sudo "$CONDA_PREFIX/bin/python" 01-chain.py
```

The `containernet>` prompt opens: leave this terminal open, the network lives as long as the CLI.

### 2. One terminal per host, with `mnexec`

To run iperf you need two programs at the same time: the server on `h2` and the client on `h1`. So open **two more terminals**: one becomes `h2`, the other `h1`.

![Three terminals: the network, h2, h1](img/terminals.svg)

Every Mininet host is a shell (`bash ... mininet:h1`) in its own **network namespace**: its own interfaces, IP addresses and routing table. `mnexec -a <PID>` runs a command inside the namespace of the process `<PID>`, and `pgrep -f "mininet:h1$"` finds the PID of the shell of `h1`.

**Terminal 2**, becomes `h2`:

```bash
sudo mnexec -a $(pgrep -f "mininet:h2$") bash
```

**Terminal 3**, becomes `h1`:

```bash
sudo mnexec -a $(pgrep -f "mininet:h1$") bash
```

The prompt becomes `root@...`, the same in both: check where you are with

```bash
ip addr
```

In terminal 3 you see `h1-eth0` with `10.0.0.1`, in terminal 2 `h2-eth0` with `10.0.0.2`. Leave a host with `exit`.

- The `$` at the end of `"mininet:h1$"` is needed: without it, `h1` would also match `h10`, `h11`, ...
- Only the network is the one of the host: the files and the processes are those of your machine.
- With **tmux**, the three terminals fit in one window: `tmux`, then `Ctrl+b %` (split left/right), `Ctrl+b "` (split top/bottom), `Ctrl+b` + arrow to move.

### 3. Ping: RTT and loss

In terminal 3 (`h1`):

```bash
ping -c 10 10.0.0.2
```

The RTT is about **20 ms**. The first ping is often slower: before it, `h1` must find the MAC address of `h2`, and the switches must learn where `h2` is. The last line summarizes min/avg/max of the RTT and the loss (`0% packet loss`).

### 4. iperf TCP: throughput

Terminal 2 (`h2`), the server:

```bash
iperf -s -i 1
```

Terminal 3 (`h1`), the client:

```bash
iperf -c 10.0.0.2 -t 10 -i 1
```

Every second the client prints a line like

```
[  1] 2.0000-3.0000 sec  1.12 MBytes  9.44 Mbits/sec
```

interval, data sent in that interval, throughput. The last line is the average over the whole test: about **9.5 Mbit/s**, a bit less than the 10 Mbit/s of the link. The server prints the same numbers from its side. Stop the server with Ctrl+C when you change test.

### 5. Change the link by hand and measure again

In `01-chain.py`, change the line of the link `s1`–`s2`:

```python
net.addLink(s1, s2, cls=TCLink, bw=10, delay='10ms')
```

Leave the CLI (`exit` in terminal 1; terminals 2 and 3 lose their host, `exit` there too), run the script again and repeat steps 2–4. Before measuring, **predict** the result.

| Change | Predict the RTT | Predict the TCP throughput |
|---|---|---|
| `bw=5` | | |
| `bw=50` | | |
| `delay='50ms'` | | |
| add `loss=1` | | |

What you should see:

- **bw** changes the throughput, not the RTT of a ping (a ping packet is small).
- **delay** changes the RTT; TCP needs a few seconds more to reach the full speed (look at the first lines of `-i 1`).
- **loss**: ping loses about 2% of the packets, but the TCP throughput falls much more than 1%: TCP takes every loss as a sign of congestion and slows down. Why, in detail: [09_CONGESTION_CTL](../../09_CONGESTION_CTL/), [10_PERFORMANCE_IPERF](../../10_PERFORMANCE_IPERF/).

### 6. iperf UDP: send faster than the link

UDP has no congestion control: iperf sends at the rate you ask with `-b`, and what does not fit is lost. Use `01-chain.py` with `bw=10`.

Terminal 2 (`h2`):

```bash
iperf -s -u -i 1
```

Terminal 3 (`h1`), first below, then above the link speed:

```bash
iperf -c 10.0.0.2 -u -b 5M -t 10 -i 1
iperf -c 10.0.0.2 -u -b 20M -t 10 -i 1
```

Read the **server** report: the column `Lost/Total Datagrams`. At 5 Mbit/s almost nothing is lost; at 20 Mbit/s the server receives about 10 Mbit/s and about **half** of the datagrams are lost. The client does not know: it reports the rate at which it *sent*.

### 7. The bottleneck

![Topology of 02-bottleneck.py](img/bottleneck.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 02-bottleneck.py
```

All links at 100 Mbit/s, except one at 10 Mbit/s. TCP throughput: about **10 Mbit/s**, not 100: the slowest link decides. Try `bw=50` and `bw=2` on the line `# the bottleneck`, then all at 100. With all the links at the same speed, the chain is as fast as one link: the delays add up (see *Background*), the bandwidths do not.

### 8. Two flows share the bottleneck

![Topology of 03-two-senders.py](img/two_senders.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 03-two-senders.py
```

One iperf server serves one client at a time: with a single server, the second client would wait until the first one ends. So `h2` runs **two servers, on two ports**, each in its own terminal, and each client talks to its own port. Five terminals:

![Five terminals: two servers in h2, clients in h1 and h3](img/terminals_two_flows.svg)

Terminals 2 and 4 both enter `h2`; terminal 3 enters `h1`, terminal 5 enters `h3`:

```bash
sudo mnexec -a $(pgrep -f "mininet:h2$") bash     # terminals 2 and 4
sudo mnexec -a $(pgrep -f "mininet:h1$") bash     # terminal 3
sudo mnexec -a $(pgrep -f "mininet:h3$") bash     # terminal 5
```

The two servers:

```bash
iperf -s -p 5001 -i 1      # terminal 2 (h2)
iperf -s -p 5002 -i 1      # terminal 4 (h2)
```

The two clients, started at the same time, for 20 seconds:

```bash
iperf -c 10.0.0.2 -p 5001 -t 20 -i 1      # terminal 3 (h1)
iperf -c 10.0.0.2 -p 5002 -t 20 -i 1      # terminal 5 (h3)
```

While both run, each gets about **half** of the 10 Mbit/s, and the sum stays at about 10 Mbit/s. If one starts a few seconds later, look at its first lines: the other one slows down to make room. TCP shares the bottleneck among the flows; not exactly half and half, but close.

## Part 2: the congestion window and the queue

### 9. The client and the server of lab 09 inside the hosts

`tcp_server.py` and `cwnd_client.py` of [09_CONGESTION_CTL](../../09_CONGESTION_CTL/) work in Containernet too: the server listens on all the addresses (`0.0.0.0`), the client takes the address of the server with `--ip` (default `127.0.0.1`, the loopback of lab 09).

**First the network**, in terminal 1, from this folder, as in step 1:

```bash
sudo "$CONDA_PREFIX/bin/python" 01-chain.py
```

Then the server in terminal 2 (`h2`) and the client in terminal 3 (`h1`), as in step 2. Inside `sudo mnexec ... bash` the command `python` does not exist: `sudo` replaces the `PATH`, and conda is not in it (`Command 'python' not found`). Two ways out, from terminals where you ran `conda activate cn`:

```bash
cd ../../09_CONGESTION_CTL

# a) run the program directly, with the python of the env
sudo mnexec -a $(pgrep -f "mininet:h2$") "$CONDA_PREFIX/bin/python" tcp_server.py      # terminal 2
sudo mnexec -a $(pgrep -f "mininet:h1$") "$CONDA_PREFIX/bin/python" cwnd_client.py --cc reno --time 60 --out reno.csv --ip 10.0.0.2      # terminal 3

# b) enter the host keeping your PATH: then 'python' works as usual
sudo mnexec -a $(pgrep -f "mininet:h1$") env PATH="$PATH" bash
```

`$CONDA_PREFIX` and `$PATH` are expanded by your shell **before** `sudo` starts. Then the plots as a normal user, outside the hosts:

```bash
python plot_cwnd.py reno.csv --link 10 --delay 20    # draws the BDP
python plot_thr.py  reno.csv --link 10       # the bandwidth of the link, Mbit/s
python plot_rtt.py  reno.csv --delay 20      # the RTT without queue, ms
```

`plot_cwnd.py` computes the BDP from `--link` and `--delay` (below) and draws it as a solid line. With `--queue N` (packets of the queue) it also draws a dashed line at **BDP + N**, the most the network can hold: above it the queue overflows. Give the queue of the script you ran, and change it together with `max_queue_size` or `buffer`.

Do not run `emulate_channel.sh` here: it works on the loopback, while here the `TCLink` makes bandwidth and delay.

**The BDP of this network.** Bandwidth × RTT without queue: 10 Mbit/s × 20 ms = 200 kbit = 25 KB. A segment of `cwnd_client.py` carries 1000 bytes of data and takes **1066 bytes** on the link (1000 + 12 Timestamps option + 20 TCP + 20 IP + 14 Ethernet): BDP ≈ **23 segments**. When `cwnd` is above the BDP, the link is already full and the rest waits in the queue:

```
cwnd = BDP (segments "on the cable") + packets in the queue
```

### 10. `01-chain.py`: a queue of 1000 packets (bufferbloat)

`TCLink` without `max_queue_size` leaves the default of netem: a queue of **1000 packets**. Reno, 200 s on `01-chain.py`:

![cwnd of Reno with a queue of 1000 packets](img/bufferbloat_cwnd.svg)

![RTT of Reno with a queue of 1000 packets](img/bufferbloat_rtt.svg)

- **0–7 s, slow start**: `cwnd` up to ~8000. It grows linearly, not exponentially: one segment more per ACK, and the ACKs come back at the speed of the bottleneck.
- **7–22 s**: the queue overflows, but the sender knows it seconds later (RTT up to ~3.4 s): a burst of losses, and `cwnd` is cut several times, 8000 → 4000 → 2000 → 1000.
- **22–200 s, congestion avoidance**: +1 segment per RTT, with an RTT of ~1 s: `cwnd` goes from ~1000 to ~1190 in 3 minutes.
- Throughput ~9.4 Mbit/s all the time: the huge queue does not give more bandwidth, only **delay**.
- The lines (`--link 10 --delay 20 --queue 1000`): the BDP is almost on the axis, and `cwnd` goes well above BDP + 1000, at the peak and in the last minutes, without losses. A queue of 1000 packets holds more than 1000 segments: the reason is in the next step.

This is not a bug of the emulator: it is **bufferbloat**, seen on real home routers and modems with big buffers. A loss-based TCP (Reno, Cubic) fills any buffer in front of the bottleneck. Try: while the client runs, `ping 10.0.0.2` from another shell of `h1`: about 1 s instead of 20 ms, the video call that freezes while someone uploads a file. The real fix is an AQM (Active Queue Management) such as `fq_codel`, which drops packets when they stay in the queue too long, not when the queue is full.

### 11. `04-chain-queue.py`: a queue of 50 packets, and TSO/GSO

`04-chain-queue.py` adds `max_queue_size=50` to the link `s1`–`s2`. Run it as in step 9.

The first time we ran it, `cwnd` went up to ~105, more than the 23 + 50 = 73 the network should hold. The reason is **TSO/GSO** (TCP / Generic Segmentation Offload): the kernel builds big packets with several segments inside, and cuts them into segments as late as possible. The queue counts *packets*: with offload on, the queue of 50 held ~97 KB, ~1.8 segments per packet. With offload off, one packet = one segment (53 300 bytes = 50 × 1066):

![cwnd of Reno, queue of 50: offload on, then off](img/tso_cwnd.svg)

The two runs are one after the other: on the left offload on (`cwnd` 50–105), on the right off (`cwnd` 17–62), same throughput (~9.4 Mbit/s). The lines are drawn with `--link 10 --delay 20 --queue 50`: with offload on, `cwnd` goes above BDP + 50, a sign that the queue holds more segments than packets. `04-chain-queue.py` now turns it off with `ethtool -K <interface> tso off gso off`, as `emulate_channel.sh` does on the loopback in lab 09.

- What TSO/GSO are: [Segmentation Offloads](https://docs.kernel.org/networking/segmentation-offloads.html) (kernel documentation).
- The command: `man ethtool` (option `-K`); the current state: `ethtool -k <interface>`.

With offload off, the peak is 62, not 73: the next step explains the 11 missing places.

### 12. `05-chain-experiment.py`: the experiment in one script, and the queue

![Topology of 05-chain-experiment.py](img/chain_split.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 05-chain-experiment.py
```

No `mnexec` and no extra terminals: `h2.cmd(...)` and `h1.cmd(...)` run the commands in the shell of the host, inside its namespace. The server starts in the background (`&`), the client runs for 30 s, then the script stops the server and the network. The output is `cubic.csv` and `server.log` in this folder; the plot: `python ../../09_CONGESTION_CTL/plot_cwnd.py cubic.csv --link 10 --delay 20 --queue 10`. In the hosts it uses `sys.executable`, the python that runs the script (the one of the env): plain `python` would not be found.

**Why the delay is on another link.** netem makes the delay as a **waiting room on the output interface**: every packet stays in the qdisc for 10 ms. With delay and queue in the same netem (`TCLink(bw=10, delay='10ms', max_queue_size=50)`), the packets "in the delay" take places of the queue: 10 Mbit/s × 10 ms ≈ **12 packets**. Of the 50 places, only ~38 are queue: 23 + 38 ≈ 61, the peak of step 11. With `max_queue_size=10` on the same link nothing would be left for the queue.

In a real network the packets that propagate are on the cable, not in the buffer of the router: this is only an **artifact of the emulated delay**. With a queue of 1000 you do not see it (12 out of 1000); with a small queue it is everything. In `05` the delay is on `h1`–`s1` (no bandwidth limit: no queue ever forms there) and the queue on `s1`–`s2`: `max_queue_size` is the queue, nothing else.

**The queue is part of the experiment.** After a loss `cwnd` goes from BDP + queue to β × (BDP + queue); the link stays full only if this is still ≥ BDP:

```
queue >= BDP x (1 - beta) / beta
```

| | β | minimum queue | with BDP = 23 |
|---|---|---|---|
| Reno | 0.5 | queue ≥ BDP | 23 |
| Cubic | 0.7 | queue ≥ 0.43 × BDP | 10 |

Predict, then measure: change `max_queue_size` (1, 5, 10, 23, 50) and `--cc` (`cubic`, `reno`).

What we measured: `cwnd_probe.py` (one line per ACK), 30 s per run, values after the first 5 s; throughput from the bytes received by `tcp_server.py`. With BDP = 23 segments, BDP + queue is the highest `cwnd`, and the lowest `cwnd` tells if the link stays full (≥ 23).

| Queue | Cubic: Mbit/s, `cwnd`, RTT | Reno: Mbit/s, `cwnd`, RTT |
|---|---|---|
| 1 | 0.94, `cwnd` 2–6, RTT 26–39 ms | 0.97, `cwnd` 2–6, RTT 25–34 ms |
| 5 | 8.91, `cwnd` **20**–29, RTT 20–24 ms | 7.85, `cwnd` **15**–30, RTT 20–24 ms |
| 10 | **9.35**, `cwnd` **23**–34, RTT 21–29 ms | 8.73, `cwnd` **17**–35, RTT 21–29 ms |
| 23 | 9.38, `cwnd` 32–47, RTT 28–40 ms | **9.36**, `cwnd` **23**–48, RTT 21–40 ms |
| 50 | 9.38, `cwnd` 51–74, RTT 44–63 ms | 9.37, `cwnd` 37–75, RTT 32–63 ms |

9.38 Mbit/s is the most the link can deliver: of the 1066 bytes of a segment on the link, 1000 are data (10 × 1000 / 1066).

- **The minimum queue is where the lowest `cwnd` reaches the BDP** (bold): 10 for Cubic, 23 for Reno, as the formula says. Below it, after each loss `cwnd` falls under 23 and the link is idle for a while: Cubic 8.91 with a queue of 5, Reno 8.73 with 10 and 7.85 with 5. Reno loses more, because it cuts more (× 0.5 against × 0.7).
- **Above the minimum the throughput does not grow** (9.35–9.38), **the RTT does**: with a queue of 50 it goes up to 63 ms, three times the 20 ms of the cable. A full queue of N packets adds N × 0.85 ms (one packet of 1066 bytes at 10 Mbit/s).
- **The highest `cwnd` is BDP + queue**: 23 + 50 = 73, measured 74–75.
- **Queue 1**: under 1 Mbit/s for both, `cwnd` 2–6. TCP sends **bursts** of 2–3 segments (one ACK every two segments, plus the growth of `cwnd`), and the link of `h1` is much faster than 10 Mbit/s: a burst arrives at `s1` at once, and one place cannot hold it. A real router with a buffer of 1 packet does the same.

**BBR**: `--cc bbr` works if the kernel has the module: `sudo modprobe tcp_bbr` once (the kernel is shared by all the hosts). BBR does not slow down on losses: with a small queue, expect a flat `cwnd`, an RTT always at the maximum and continuous losses.

### 13. `BufferLink`: extending Mininet

Moving the delay to another link works for a chain; in a bigger topology the bottleneck link must have **its own propagation delay and its own buffer**, independent, as a real link. `TCLink` cannot: it always puts delay and queue in the same netem.

Mininet is a **Python library**, made to be extended: `TCLink` is only a `Link` whose two interfaces are `TCIntf`, and `TCIntf.config()` is the method that runs the `tc` commands. [buffer_link.py](buffer_link.py) defines a `BufferIntf` that runs other commands, and a `BufferLink` that uses it: three qdiscs in a row on each interface of the link.

![qdiscs of TCLink and of BufferLink](img/buffer_link.svg)

| qdisc | role | drops? |
|---|---|---|
| `netem delay 10ms loss 0% limit 100000` | the cable: holds each packet for the delay | only at random, with `loss=` |
| `pfifo limit 10` | the buffer of the output port of the switch | yes, when full |
| `tbf rate 10mbit` | the line: sends at 10 Mbit/s | no |

In the script it is one line:

```python
from buffer_link import BufferLink
net.addLink(s1, s2, cls=BufferLink, bw=10, delay='10ms', buffer=10)            # no random loss
net.addLink(s1, s2, cls=BufferLink, bw=10, delay='10ms', buffer=10, loss=1)    # 1% random loss on the cable
```

| parameter | what it is | qdisc |
|---|---|---|
| `bw` | link speed, Mbit/s | `tbf` |
| `delay` | propagation delay, each way | `netem` |
| `buffer` | packets of the output buffer, each direction | `pfifo` |
| `loss` | random loss on the cable, %, each direction (default 0) | `netem` |

`loss=1` adds 1% of random loss on the cable, as in a `TCLink` (each direction): with `buffer` you get two kinds of loss, the random one (`netem`) and the one of the full buffer (`pfifo`), counted apart by `tc -s qdisc`.

`buffer` has nothing to do with `max_queue_size`: it is the buffer of each output port of the link (`s1-eth2` towards `s2`, `s2-eth1` towards `s1`). Do not pass `max_queue_size` to a `BufferLink`.

**Check.** The experiment of `05` (Cubic, 10 Mbit/s, 10 ms each way, buffer of 10) with a `BufferLink` gives the same result: 9.32 Mbit/s, `cwnd` 23–34, RTT 20.7–29 ms.

![cwnd of Cubic with a BufferLink, buffer of 10 packets](img/buffer10_cwnd.svg)

`cwnd` swings between the two lines: up to BDP + buffer (33.5, the buffer overflows: loss), down to the BDP (23.5, 0.7 × 34 after the loss). It never goes below the BDP: the link is always full.

While it runs, `tc -s qdisc show dev s1-eth2` (from your machine: the switches are not in a namespace) shows the separation: netem holds ~21 packets, of which ~9 in the `pfifo` and ~12 in the delay; the drops are counted only in the `pfifo`.

> **When you need it.** Not always. `TCLink` is fine when you measure RTT and throughput with ping and iperf (steps 1–8), and when the queue is big compared to bandwidth × delay of the link (1000 places against 12). `BufferLink` matters when the **size of the buffer is what you study** and it is small, or when bandwidth × delay is large: at 100 Mbit/s and 50 ms about 590 packets are "in the delay", and even the default queue of 1000 is no longer what it says.

### 14. `06-chain-buffer.py`: how big must the buffer be?

Steps 10–13 showed the two ways to get it wrong: a **big** buffer (step 10) gives the same throughput and a huge delay; a **small** buffer (step 12, queue 1) loses throughput. Between them there is a best size, and it can be computed.

![Topology of 06-chain-buffer.py](img/chain_buffer_opt.svg)

**1. When is the link full?** Without a queue the sender puts at most `cwnd` segments on the path per RTT: its rate is `cwnd / RTT0`. The link is full when this rate reaches the link capacity C:

```
cwnd / RTT0 >= C   <=>   cwnd >= C x RTT0 = BDP
```

`cwnd` above the BDP: the link is full and the rest waits in the buffer. Below: the link is idle part of the time.

**2. The smallest buffer (throughput).** Reno and Cubic grow `cwnd` until the buffer overflows, then multiply it by β:

```
before the loss:   cwnd = BDP + B            (cable full + buffer full)
after the loss:    cwnd = beta x (BDP + B)   (the lowest point of the sawtooth)
link always full:  beta x (BDP + B) >= BDP   =>   B >= BDP x (1 - beta) / beta
```

**3. The largest buffer (delay).** A full buffer of B packets adds B / C seconds to the RTT:

```
RTT_max = RTT0 + B / C        with B = BDP:  RTT_max = 2 x RTT0
```

A buffer bigger than the minimum gives **no more throughput, only delay**: that is bufferbloat (step 10).

**4. One factor per TCP.** The optimal buffer is `factor x BDP`:

| TCP | how it reacts to a full buffer | factor |
|---|---|---|
| Reno | loss → `cwnd` × 0.5 | (1 − 0.5) / 0.5 = **1** |
| Cubic | loss → `cwnd` × 0.7 | (1 − 0.7) / 0.7 = **0.43** |
| BBR | does not cut `cwnd` at a loss: it sends at the bandwidth it has measured, and probes for more with a **pacing gain** of 1.25 for one RTT (below) | **0.25** |

BBR is a different idea: Reno and Cubic **fill the buffer until it overflows** (the loss is their signal), BBR tries to **keep it empty**. The numbers of BBR are not to learn by heart; the idea is.

**Where the 0.25 comes from.** BBR keeps two estimates: the bandwidth of the bottleneck (the highest delivery rate it has measured) and the minimum RTT (the RTT with an empty buffer); their product is the BDP. It does not send whole windows at once: it **paces** the segments, one every MSS / rate seconds, at

```
sending rate = pacing gain x estimated bandwidth
```

To find out if more bandwidth has become free, it repeats a cycle of 8 phases of one RTT each (state ProbeBW), with the pacing gains 1.25, 0.75, then six times 1:

![BBR ProbeBW: pacing gain and data in flight over two cycles](img/bbr_probebw.svg)

- **1.25** (probe): for one RTT it sends 25% faster than the link. The link still delivers only at its rate, so the extra 0.25 × bandwidth × RTT = **0.25 × BDP** waits in the buffer. If the bandwidth has grown, the delivery rate grows too, and BBR raises its estimate.
- **0.75** (drain): for one RTT it sends 25% slower: the queue made in the previous phase empties.
- **1** (cruise): six RTTs at exactly the estimated bandwidth: about one BDP in flight, buffer empty.

So the buffer must hold 0.25 × BDP, once every 8 RTTs. BBR also limits `cwnd` to **2 × BDP** (the cwnd gain), as a safety net: one BDP on the cable, at most about one BDP in the buffer, however big the buffer is. In our run with a buffer of 1000, `cwnd` stayed at ~104 ≈ 2.2 × BDP, while the segments in flight were ~54: the pacing, not `cwnd`, decides how much is sent.

References:
- [tcp_bbr.c](https://github.com/torvalds/linux/blob/master/net/ipv4/tcp_bbr.c), the BBR of the Linux kernel used here: the array `bbr_pacing_gain` (5/4, 3/4, then six times 1), `CYCLE_LEN 8`, `bbr_cwnd_gain` (2). The comment at the start of the file explains the whole algorithm.
- [BBR: Congestion-Based Congestion Control](https://queue.acm.org/detail.cfm?id=3022184), Cardwell et al., ACM Queue 2016: the original article, with figures of the probe and drain phases.
- [draft-ietf-ccwg-bbr](https://datatracker.ietf.org/doc/draft-ietf-ccwg-bbr/), the IETF description of BBR version 3: the phases are organized differently (ProbeBW_UP, DOWN, CRUISE, REFILL), the idea of probing with a gain of 1.25 is the same.

**5. Computed or measured?** The three factors do not have the same weight.

| | Reno, Cubic | BBR |
|---|---|---|
| the model | exact: `cwnd` grows to BDP + B, then × β, every time | idealized: it ignores the ACKs that arrive in groups (delayed ACK), the errors of the estimates of bandwidth and RTT, the start of the connection |
| the optimal buffer | **computed**: the formula is enough | **estimated** with the formula (0.25 × BDP is a lower bound), then **measured** |
| our runs | buffer 24: `cwnd` 36–71, RTT max 60 ms; buffer 977: RTT max 873 ms. As predicted, to the packet | predicted 12 places, BBR used up to **21** (≈ 0.45 × BDP), with a buffer of 1000 |
| buffer smaller than the optimum | less throughput: the link empties after each loss | losses, but the same throughput: BBR does not slow down at a loss |
| buffer bigger than the optimum | **more delay**, in proportion to B: RTT_max = RTT0 + B / C | **nothing changes**: BBR does not use the places it does not need (buffer 1000: RTT 45–55 ms) |
| the optimum is | a **point** | a **threshold**: above it, any size is the same |

For Reno and Cubic the optimal buffer is computed; for BBR it is estimated and checked, and it matters little, because BBR does not fill the buffer. A wrong guess by excess costs nothing with BBR, and costs delay with Reno and Cubic.

**The script.** The first lines are the experiment:

```python
l4_cc = "bbr"      # reno, cubic or bbr
link = 10          # Mbit/s of the bottleneck
delay = 20         # ms of propagation delay, each way: RTT = 2 x delay
```

From them it computes the BDP in segments (1066 bytes on the link each: 1000 of data + 66 of headers), chooses `factor` from `l4_cc`, and builds the `BufferLink` with `buffer = round(factor x BDP)`. Then, as in `05`, it starts `tcp_server.py` on `h2` and `cwnd_probe.py` on `h1` for 30 s, and saves the samples in a file whose name says the experiment: `bbr_q12_rtt40_link10.csv` = BBR, buffer 12, RTT 40 ms, link 10 Mbit/s.

```bash
sudo "$CONDA_PREFIX/bin/python" 06-chain-buffer.py
python plot_all.py bbr_q12_rtt40_link10.csv        # as a normal user (conda activate cn)
```

`plot_all.py` reads link, RTT and buffer from the file name and draws `cwnd` (with the lines BDP and BDP + buffer) and the RTT (with the line RTT0), alone and one above the other in `..._all.png`. The **throughput** is in the output of the script: `server.log` prints the bytes received by `h2`, throughput = bytes × 8 / 30 s. It is measured at the receiver, on purpose (step 15).

**Predict, then measure.** With `link = 10`, `delay = 20`: RTT0 = 40 ms, C ≈ 1173 packets/s (0.85 ms each), BDP ≈ 47 segments.

| TCP | buffer | `cwnd` predicted | RTT predicted | measured: `cwnd`, RTT, Mbit/s |
|---|---|---|---|---|
| Reno | 47 | 47 – 94 | 40 – 80 ms | |
| Cubic | 20 | 47 – 67 | 40 – 57 ms | |
| BBR | 12 | about 47 – 60 | about 40 – 50 ms | |

Then change the buffer by hand, `buffer_seg = round(factor * bdp_seg / 2)` and `round(factor * bdp_seg * 20)`, and answer for each run:

- **Is the link always full?** In the plot of `cwnd`: does it go below the BDP line after a loss? In the plot of the RTT: does it stay flat on RTT0 for a while (empty buffer, idle link)?
- **Is there bufferbloat?** In the plot of the RTT: does it ever come back to RTT0, or is there a queue that never empties?

Expected: with half the buffer Reno and Cubic lose some throughput, BBR loses packets but not throughput (it does not slow down at a loss); with 20 times the buffer Reno and Cubic fill it (RTT up to 20 times RTT0), BBR does not use it.

> **Final test.** A `BufferLink` may already be the default configuration of an exercise of the final test. Read `cls=BufferLink, bw=..., delay=..., buffer=N` as: a link with that bandwidth, that propagation delay, and an output buffer of N packets per direction.

### 15. From the theory to the practice

The formulas of step 14 are simple; getting the measured numbers to match them was not. Each row is a problem we met while building these steps: the symptom, the cause, and what fixes it. They are the typical traps of every network experiment.

| Problem | Symptom | Cause | Fix |
|---|---|---|---|
| **Units** | "optimal" queue of 400: RTT 200–360 ms, a standing queue | 10 Mbit/s × 40 ms = 400 **kbit**, not 400 packets | BDP in packets: 400 000 / (1066 × 8) ≈ 47 |
| **One-way delay and RTT** | BDP half of the real one | `delay='20ms'` in Mininet is **each way**: RTT = 40 ms | `plot_all.py` and the formulas take the **RTT** |
| **Delay and queue in one netem** (`TCLink`) | `max_queue_size=47` behaves as a queue of 24: `cwnd` 36–71, below the BDP after each loss, 8.9 instead of 9.3 Mbit/s | the ~23 packets "in the delay" take places of the queue (step 12) | `BufferLink` (step 13), or `max_queue_size` = buffer + C × delay |
| **TSO/GSO** | queue of 1000: `cwnd` up to 8000, RTT up to 6 s | one "packet" in the queue carries several segments (step 11) | `ethtool -K <interface> tso off gso off` |
| **Slow start overshoot** | first peak of `cwnd` = **2 ×** (BDP + buffer), then a burst of losses | the sender learns of the loss one RTT later, and in slow start `cwnd` doubles every RTT | not an error: compare with the theory only after the first seconds (Cubic limits it with HyStart: it leaves slow start when the RTT grows) |
| **Too short a run** | Reno with a big buffer: only one tooth of the sawtooth in 60 s | +1 segment per RTT, and the RTT is ~0.5–0.9 s | longer runs, or a smaller buffer |
| **Sampling** | `cwnd_client.py` reads `cwnd` every 50 ms: short sawtooth teeth fall between two samples | the kernel changes `cwnd` at every ACK | `cwnd_probe.py`: one line per ACK, from the kernel tracepoint `tcp_probe` |
| **The tracepoint inside a host** | `cwnd_probe.py`: no `/sys/kernel/tracing/trace_clock` | `mnexec` gives each host its own `/sys`, without the tracing filesystem | `cwnd_probe.py` mounts it (`mount -t tracefs`), only for that host |
| **Throughput from the ACKs** | at the sender, peaks of 25 Mbit/s on a 10 Mbit/s link, and drops to 0 | after a loss the cumulative ACK stops, then jumps over hundreds of segments at once; iperf at the sender has a similar problem (it counts the bytes written in the socket buffer) | measure at the **receiver** (`server.log`; the `receiver` line of iperf) |
| **What `tcp_probe` shows** | `ssthresh` grows together with `cwnd` | outside a recovery the tracepoint gives max(`ssthresh`, ¾ `cwnd`); each line has the values **before** that ACK | read `ssthresh` only at the losses |
| **BBR** | `congestion control 'bbr' not available` | BBR is a kernel module | `06-chain-buffer.py` runs `modprobe tcp_bbr` |

### 16. `07-high-speed.py`: an ultra-high-speed link

The same chain, still without routers, with a link like the ones of a backbone: **10 Gbit/s**. The script runs the iperf server on `h2` and the iperf client on `h1`, first UDP and then TCP, and prints everything on the screen: no file is saved.

![h1 – s1 – s2 – h2, BufferLink s1–s2 at 10 Gbit/s, 1 ms, buffer 100; MTU 64000](img/chain_high_speed.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 07-high-speed.py
```

**Packets per second, not bytes.** At 10 Gbit/s with packets of 1500 bytes the path must carry 830 000 packets per second: each one is a system call in iperf, a pass in two switches and three qdiscs. The CPU gives up before the link: one iperf flow stops at ~6 Gbit/s. The cure is bigger packets: the MTU is a property of each interface (`ip link set dev ... mtu`), and must be the same along all the path.

| MTU (bytes) | datagram of iperf `-l` | packets/s at 10 Gbit/s | one UDP flow |
|---|---|---|---|
| 1500 (Ethernet) | 1472 | ~830 000 | ~6 Gbit/s |
| 9000 (jumbo frames) | 8972 | ~140 000 | ~8.4 Gbit/s |
| **64000** (veth: up to 65535) | 63972 | ~19 500 | **10 Gbit/s** |

Real Ethernet cards stop at 9000; they reach 100 Gbit/s because the card itself cuts and glues the segments (TSO, GRO): the CPU sees packets of 64 KB, as here.

What you see (the measurement of a run):

- `ping -M do -s 63972`: one packet of 64000 bytes goes through without fragments; RTT ~2 ms.
- **UDP**: the client writes 11 Gbit/s, the server receives **9.97 Gbit/s**: the link is full. The rest is lost in the buffer: 19971 of 214942 datagrams, 9.3%. The *Server Report* printed by the client says `(0%)`, always, even at 25% loss: iperf 2.2.1 probably divides `lost/total` between integers (0 whenever lost < total). Read the two numbers, or the output of the server, which is correct.
- **TCP**: one flow, **9.94 Gbit/s**. TCP finds the rate of the link by itself, without losing 10% of the data.
- BDP = 10 Gbit/s × 2 ms = 2.5 MB = 39 packets of 64000 bytes: a buffer of 100 packets is about 2.5 × BDP.

Try `MTU = 9000` and `MTU = 1500` in the script: same link, less throughput. Remember the `-l` of the server: if it is smaller than the datagrams, the server cuts them and measures less than what arrives.

### Clean up

If a script stops in the middle (Ctrl+C, closed terminal), the next run fails with `File exists`. Clean everything with:

```bash
sudo "$CONDA_PREFIX/bin/mn" -c
```
