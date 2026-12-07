# 12.3 Subnetting

Kurose & Ross: Ch. 4, Sec. 4.3 (IPv4 addressing, subnets, CIDR).

One block of addresses, **192.168.10.0/24**, split into subnets of different sizes: each one gets the **smallest mask** that holds its hosts. In 01 a router `r1` joins three subnets; in 02 there are two routers, and the link between them is a subnet too: a **/30**. In each subnet a switch and one test host. Every address is written by hand with `ip addr add`, as on real machines, and the ping tests check that the plan works.

| File | What it does |
|---|---|
| `01-subnets.py` | three subnets (/25, /26, /27), `r1` in the middle, the ping tests, then the CLI |
| `02-two-routers.py` | the same three subnets on two routers, joined by a /30; links with fixed channels (`BufferLink`); static routes, the ping tests, then the CLI |
| `03-performance-test.py` | the network of 02 with the buffers sized for Reno (BDP of each link); an iperf TCP test through the 100 Mbit/s bottleneck |
| `buffer_link.py` | the `BufferLink`: bandwidth, delay and buffer kept apart (see [12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md), step 13) |

In [12_6_MONITORING](../12_6_MONITORING/README.md), section 3, `01-subnets.py` is connected to a controller that measures the bandwidth of every port: an example of how to change a script that already exists.

Run them from this folder, with `conda activate cn`, as the scripts of [12_2_FORWARDING](../12_2_FORWARDING/README.md): devices, physical links, then the IP configuration of each device.

## 1. The address plan

The requirement: three subnets with 100, 50 and 20 hosts, inside 192.168.10.0/24.

A subnet with prefix length `/p` has 2<sup>32−p</sup> addresses; two are not for the hosts: the first (the **network** address) and the last (the **broadcast** address). So the hosts are 2<sup>32−p</sup> − 2, and each subnet takes the smallest one that is enough:

| Subnet | Hosts needed | Prefix | Addresses | Hosts | Mask |
|---|---|---|---|---|---|
| A | 100 | /25 | 128 | 126 | 255.255.255.128 |
| B | 50 | /26 | 64 | 62 | 255.255.255.192 |
| C | 20 | /27 | 32 | 30 | 255.255.255.224 |

Place them from the **largest**: a subnet of 2<sup>n</sup> addresses must start at a multiple of 2<sup>n</sup>, and in this order each one starts where the previous one ends:

| Subnet | Network | First host | Last host | Broadcast | Router `r1` | Test host |
|---|---|---|---|---|---|---|
| A | 192.168.10.0/25 | .1 | .126 | .127 | 192.168.10.1 (`r1-eth0`) | `h1` 192.168.10.100 |
| B | 192.168.10.128/26 | .129 | .190 | .191 | 192.168.10.129 (`r1-eth1`) | `h2` 192.168.10.150 |
| C | 192.168.10.192/27 | .193 | .222 | .223 | 192.168.10.193 (`r1-eth2`) | `h3` 192.168.10.200 |
| free | 192.168.10.224/27 | | | | | |

The router takes the first address of each subnet: it is the **default gateway** of the hosts of that subnet.

![Topology of 01-subnets](img/subnets.svg)

## 2. Run 01

```bash
sudo "$CONDA_PREFIX/bin/python" 01-subnets.py
```

The script writes the addresses: the number after `/` is the mask.

```python
r1.cmd('ip addr add 192.168.10.1/25 dev r1-eth0')
h1.cmd('ip addr add 192.168.10.100/25 dev h1-eth0')
h1.cmd('ip route add default via 192.168.10.1')
```

Then it prints the table of `r1`: one **connected** row per subnet, written by Linux from the address and the mask of each interface, with no `ip route add`:

```
192.168.10.0/25 dev r1-eth0 proto kernel scope link src 192.168.10.1
192.168.10.128/26 dev r1-eth1 proto kernel scope link src 192.168.10.129
192.168.10.192/27 dev r1-eth2 proto kernel scope link src 192.168.10.193
```

Then the ping tests: each host to its gateway (`ttl=64`, no router crossed) and to the hosts of the other subnets (`ttl=63`, one router crossed). All of them must answer.

## 3. What the mask does

Before sending, a host decides with its own mask whether the destination is in its subnet:

- **same subnet**: it sends the packet directly, to the MAC of the destination (ARP);
- **another subnet**: it sends the packet to the gateway.

`h1` (192.168.10.100/25) sends to 192.168.10.150: the first 25 bits of 150 give 192.168.10.128, not 192.168.10.0: another subnet, so `h1` sends to 192.168.10.1. In binary, the last byte: 150 = `1`0010110, 100 = `0`1100100: the 25th bit differs.

```
containernet> h1 ip addr show h1-eth0
containernet> h1 ip route
containernet> r1 ip route get 192.168.10.150
```

`ip addr` shows `inet 192.168.10.100/25 brd 192.168.10.127`: Linux computes the broadcast address from the mask. `ip route get` tells which row `r1` uses for a destination: `dev r1-eth1`, subnet B.

As in 12_2, use the addresses in the CLI (`h1 ping 192.168.10.150`), not the names: Mininet does not know the addresses we assign, and `pingall` does not work.

## 4. Two routers: the /30

![Topology of 02-two-routers](img/two_routers.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 02-two-routers.py
```

The same three LANs, but A is on `r1`, B and C are on `r2`. The cable between `r1` and `r2` is a subnet too: its two ends need an address each, in the same subnet. It has only **two** devices: the smallest subnet that holds them is the /30, 2<sup>2</sup> = 4 addresses, 2 for the hosts:

| Subnet | Hosts needed | Network | Mask | `r1` | `r2` | Broadcast |
|---|---|---|---|---|---|---|
| link `r1`–`r2` | 2 | 192.168.10.224/30 | 255.255.255.252 | .225 (`r1-eth1`) | .226 (`r2-eth0`) | .227 |

It goes right after C, in the first free block: 192.168.10.224 is a multiple of 4. The addresses from 192.168.10.228 to .255 stay free. A link between two routers has no switch: `net.addLink(r1, r2, ...)`.

**The channels.** Every link is a `BufferLink` ([buffer_link.py](buffer_link.py), see [12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md), step 13) with fixed values: the LANs at 1 Gbit/s with 1 ms of propagation delay, the /30 between the routers at 100 Mbit/s with 20 ms, as a link between two sites; a buffer of 100 packets everywhere.

```python
net.addLink(r1, r2, cls=BufferLink, bw=100, delay='20ms', buffer=100)    # the /30
net.addLink(h1, s1, cls=BufferLink, bw=1000, delay='1ms', buffer=100)    # a LAN link
```

**Static routes.** Each router writes by itself only the rows of its **connected** subnets. `r1` does not know B and C, `r2` does not know A: they need a row each, towards the other end of the /30:

```python
r1.cmd('ip route add 192.168.10.128/26 via 192.168.10.226')    # B, behind r2
r1.cmd('ip route add 192.168.10.192/27 via 192.168.10.226')    # C, behind r2
r2.cmd('ip route add 192.168.10.0/25 via 192.168.10.225')      # A, behind r1
```

The `via` is an address of the /30: the next router must be in a subnet connected to the router that writes the route. The script prints the two tables and pings. The RTT is the sum of the delays crossed, there and back:

| Ping | Links crossed (each way) | RTT | `ttl` |
|---|---|---|---|
| `h1` → `r1` (192.168.10.225) | 2 LAN | ~4 ms | 64 |
| `h1` → `r2` (192.168.10.226) | 2 LAN + the /30 | ~44 ms | 63 |
| `h1` → `h2`, `h3` | 4 LAN + the /30 | ~48 ms | 62 |
| `h2` → `h3` | 4 LAN | ~8 ms | 63 |

```
containernet> r1 ip addr show r1-eth1
containernet> r1 ip route get 192.168.10.150
containernet> h1 tracepath -n 192.168.10.150
```

`ip addr` shows `inet 192.168.10.225/30 brd 192.168.10.227`. `ip route get` gives `via 192.168.10.226 dev r1-eth1`. `tracepath` lists the routers crossed: 192.168.10.1 (`r1`), 192.168.10.226 (`r2`), then `h2`.

## 5. A performance test on the plan

```bash
sudo "$CONDA_PREFIX/bin/python" 03-performance-test.py
```

The network of 02, with the same channels; only the buffers change: no more 100 packets everywhere, but the BDP of each link:

| Link | Rate | Delay (each way) | Buffer |
|---|---|---|---|
| LANs (host–switch, switch–router) | 1 Gbit/s | 1 ms | BDP of the link: 3963 packets |
| `r1`–`r2` (the /30) | **100 Mbit/s** | **20 ms** | BDP of the link: **396** packets |

**The buffer, for Reno.** From `h1` to `h2` a packet crosses 4 LAN links and the /30: with the buffers empty (the *optimistic* RTT, propagation only) RTT<sub>0</sub> = 2 × (4 × 1 + 20) = **48 ms**. For Reno the smallest buffer that keeps the link always full is the BDP (factor 1, [12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md), step 14): rate × RTT<sub>0</sub>, in packets of 1514 bytes (1448 of data):

- `r1`–`r2`: 100 Mbit/s × 48 ms = 600 KB = **396 packets**;
- LANs: 1 Gbit/s × 48 ms = 6 MB = 3963 packets. They never fill: the LANs are 10 times faster than the bottleneck.

The script computes them from the parameters at the top, so change the rates and the delays there.

**The test.** TCP Reno on `h1` and `h2` (`sysctl net.ipv4.tcp_congestion_control=reno`, each host has its own), the ping with the network empty (~48 ms), then 30 s of iperf from `h1` to `h2` with `-R`: the client on `h2` receives and measures, at the receiver. Expected: a bit less than 100 Mbit/s, at most 100 × 1448 / 1514 = 95.6 Mbit/s of data. At the end, `tc -s qdisc` of `r1-eth1`: the packets sent and dropped by the buffer of the bottleneck.

With the buffer full the RTT grows up to RTT<sub>0</sub> + buffer / rate = 48 + 396 × 1514 × 8 / 100 Mbit/s = **96 ms**: twice RTT<sub>0</sub>, the price of the full link for Reno. Check it at the CLI, during a test:

```
containernet> h1 iperf -s &
containernet> h2 iperf -c 192.168.10.100 -R -i 1 -t 30 &
containernet> h2 ping -c 20 192.168.10.100
containernet> r1 tc -s qdisc show dev r1-eth1
```

Then change `core_buffer` in the script: half the BDP (the link is not always full), 10 times the BDP (bufferbloat: same throughput, RTT up to 48 + 10 × 48 = 528 ms).

## Exercises

1. Which subnet holds 192.168.10.230? Ping it from `h1` (`h1 ping -c1 192.168.10.230`): who answers, and what?
2. Give `h3` the wrong mask, /24 instead of /27:
   ```
   h3 ip addr del 192.168.10.200/27 dev h3-eth0
   h3 ip addr add 192.168.10.200/24 dev h3-eth0
   h3 ip route add default via 192.168.10.193
   ```
   Does `h3` still reach its gateway (192.168.10.193)? And `h1` (192.168.10.100)? Does `h1` reach `h3`?
3. A fourth subnet D with 25 hosts. Where does it go? In a copy of the script add a switch `s4`, a host `h4` and the addresses, and check it with the pings.
4. Subnet A grows to 130 hosts. Which mask does it need? Does the plan still fit in 192.168.10.0/24?
5. How many addresses of A, B and C are not used by the hosts of the requirement?
6. In 02, why a /30 between the routers, and not a /29 or a /28? How many /30 links fit in the free addresses?
7. In 02, delete the route of `r2` towards A (`r2 ip route del 192.168.10.0/25`). Does `h1` reach `h2`? What does `h2 ping -c1 192.168.10.100` print?
8. In 02, replace the two routes of `r1` with one: B and C together. Which prefix? Does it cover the /30 too, and is that a problem?

<details>
<summary>Solutions</summary>

1. None: 192.168.10.224/27 is the free block. `h1` sends the packet to `r1`, and `r1` has no row for it: it answers `From 192.168.10.1 ... Destination Net Unreachable` (an ICMP message).
2. The gateway answers: it is in 192.168.10.0/24 for `h3` too. `h1` does not: for `h3`, with /24, 192.168.10.100 is in its own subnet, so `h3` asks its MAC with ARP on `s3`, and nobody answers (`Destination Host Unreachable`). `h1` does not reach `h3` either: the request arrives through `r1`, but `h3` sends the reply directly, with ARP, as before. A wrong mask breaks the traffic with the other subnets, not with the gateway.
3. In the free block: 192.168.10.224/27 (30 hosts ≥ 25).
   ```python
   s4 = net.addSwitch('s4', cls=OVSBridge)
   h4 = net.addHost('h4', ip=None)
   net.addLink(r1, s4)    # r1-eth3 (after the other three links of r1)
   net.addLink(h4, s4)
   r1.cmd('ip addr add 192.168.10.225/27 dev r1-eth3')
   h4.cmd('ip addr add 192.168.10.230/27 dev h4-eth0')
   h4.cmd('ip route add default via 192.168.10.225')
   ```
   Add the link `r1`–`s4` right after the other links of `r1`, or the interface will not be `r1-eth3`.
4. 130 + 2 > 128: A needs a /24 (254 hosts), the whole block. B and C do not fit any more: a bigger block is needed, for example 192.168.10.0/23 (A in 192.168.10.0/24, B and C in 192.168.11.0/24).
5. A: 126 − 100 = 26; B: 62 − 50 = 12; C: 30 − 20 = 10. Plus the 32 addresses of the free block.
6. A /29 has 6 host addresses, a /28 14: 4 or 12 wasted, on a link that will never have more than 2 devices. In 02, from 192.168.10.228 to .255 there are 28 addresses: 7 more /30 links.
7. No: the request arrives at `h2`, but the reply stops at `r2`, which has no row for 192.168.10.100. From `h2` the ping prints `From 192.168.10.129 ... Destination Net Unreachable`: `r2` answers with an ICMP message. A route is needed **in both directions**.
8. `r1 ip route del 192.168.10.128/26`, `r1 ip route del 192.168.10.192/27`, then `r1 ip route add 192.168.10.128/25 via 192.168.10.226`: from .128 to .255, B and C together (**aggregation**). It covers the /30 too, but the connected row 192.168.10.224/30 is longer and wins (longest prefix match, as in [12_2](../12_2_FORWARDING/README.md)): the pings still work.

</details>
