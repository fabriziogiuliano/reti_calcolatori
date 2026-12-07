# 12.6 Monitoring

The [template](../12_5_TEMPLATE_CONTROLLER/) becomes a tool: every second the controller measures the **bandwidth** of every port and the **delay** of every link.

![Topology](img/topology.svg)

| File | What it is |
|---|---|
| `monitor_bandwidth.py` | bandwidth of every port |
| `monitor_delay.py` | delay of every link |
| `monitor_full.py` | both, in one table (to read after the other two) |
| `monitor_topology.py` | the network of the picture |
| `monitor_subnets.py` | the network of [12_3_SUBNET](../12_3_SUBNET/README.md) (`01-subnets.py`), changed to be monitored (section 3) |
| `run_controller.py` | starts the controller |

Two terminals, both in this folder with `conda activate cn`:

```bash
python run_controller.py monitor_bandwidth             # terminal 1 (or monitor_delay)
sudo "$CONDA_PREFIX/bin/python" monitor_topology.py    # terminal 2
```

## 1. Bandwidth

![Bandwidth from two samples](img/bandwidth.svg)

The switch counts the bytes sent by every port. Two samples, one second apart: the difference is what the port sent in that second.

What changes from the template, in piece 3:

```python
sent = port.tx_bytes - self.last_bytes.get(key, port.tx_bytes)
self.last_bytes[key] = port.tx_bytes
print('s%d port %d: %.2f Mbit/s' % (key[0], key[1], sent * 8 / 1e6))
```

At rest everything is `0.00`. With traffic (`h2 iperf -s &`, then `h1 iperf -c h2 -t 20`), real output:

```
s1 port 1: 0.15 Mbit/s
s1 port 2: 9.70 Mbit/s
s2 port 1: 0.15 Mbit/s
s2 port 2: 9.70 Mbit/s
s3 port 1: 0.15 Mbit/s
s3 port 2: 9.70 Mbit/s
```

- **9.70 Mbit/s** on every port towards `h2`: the slowest link (10 Mbit/s, `s1`–`s2`) limits the whole path.
- **0.15 Mbit/s** towards `h1`: the TCP ACKs.

## 2. Delay

![Delay with a probe](img/delay.svg)

The controller sends a probe out of a port, with the time written inside. The switch on the other side gives it back to the controller.

What is added to the template:

| Piece | Code | Why |
|---|---|---|
| a rule | `OFPFlowMod`, match `eth_type=0x88b5` → controller | the switch gives the probes back |
| send | `OFPPacketOut` out of port 1 and 2, every second | the probe leaves |
| receive | `EventOFPPacketIn` | the probe comes back: `delay = now - time in the probe` |

Real output at rest:

```
s1 port 2 -> s2 port 1: 5.7 ms
s2 port 2 -> s3 port 1: 10.7 ms
```

About 1 ms more than the link (5 ms, 10 ms): the trip from and to the controller.

**Try it with traffic.** Start `monitor_delay` and an `iperf` from `h1` to `h2`: the delay `s1 -> s2` grows to more than one second. The probe waits in the queue of the full link, behind the packets of iperf (bufferbloat).

## 3. Monitor a network you already have

The monitor works with any network whose switches connect to it: it asks the counters of every switch that says hello. To monitor a script written without a controller, such as [`12_3_SUBNET/01-subnets.py`](../12_3_SUBNET/01-subnets.py), four changes are enough. `monitor_subnets.py` is that script with the four changes, marked `CHANGE` in the code:

| | In `01-subnets.py` | In `monitor_subnets.py` | Why |
|---|---|---|---|
| 1 | `from mininet.node import OVSBridge` | `from mininet.node import OVSKernelSwitch, RemoteController` | the classes for OpenFlow switches and a controller in another program |
| 2 | no controller | `net.addController('c0', controller=RemoteController, ip='127.0.0.1', port=6653)` | where the switches find the controller |
| 3 | `net.addSwitch('s1', cls=OVSBridge)` | `net.addSwitch('s1', cls=OVSKernelSwitch, protocols='OpenFlow13')` | an `OVSBridge` works alone and talks to no controller |
| 4 | – | `s1.cmd('ovs-ofctl -O OpenFlow13 add-flow s1 priority=0,actions=normal')`, **after** `net.start()` | with a controller the table starts empty and the switch drops everything; `monitor_bandwidth` writes no rules |

Everything else does not change: links, addresses, routes, pings. Change 4 must come after `net.start()`: before it the switches do not exist, and the command fails without a word.

```bash
python run_controller.py monitor_bandwidth              # terminal 1
sudo "$CONDA_PREFIX/bin/python" monitor_subnets.py      # terminal 2
```

Only the **switches** are measured: `r1` is a Linux host, the monitor does not see it. Port 1 of each switch goes to `r1`, port 2 to the host of the subnet.

**More than iperf.** With an iperf UDP at 200 Mbit/s between two subnets, the ports on the path show **205.7 Mbit/s**. iperf counts only its data (1470 bytes per datagram), the switch counts the whole Ethernet frame: 1470 + 8 UDP + 20 IP + 14 Ethernet = 1512 bytes. 200 × 1512 / 1470 = 205.7.

If `run_controller.py` stops with `AttributeError: 'HubThread' object has no attribute 'kill'`, another controller is already using port 6653 (`ss -ltnp | grep 6653` tells which): os-ken fails to open the port, then fails again while closing, and the second error hides the first.

## Notes

- Mininet prints `sch_htb: quantum of class ... is big` when it builds the links: harmless.
- After an interrupted run: `sudo "$CONDA_PREFIX/bin/mn" -c`.
