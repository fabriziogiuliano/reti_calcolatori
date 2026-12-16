# 12.11 VLAN

Kurose & Ross: Ch. 6, Sec. 6.4.4 (Virtual Local Area Networks).

A switch makes one LAN: a broadcast (an ARP request, a DHCP DISCOVER) reaches **all** its hosts. A **VLAN** (Virtual LAN) splits one physical switch into several separate LANs, by configuration, without changing the cables. Here: the VLANs on one switch, the **trunk** between two switches, then a router that joins the VLANs.

| File | What it does | Slides (`mininet-03`) |
|---|---|---|
| `01-port_vlan.py` | one switch, two VLANs: each port belongs to one VLAN | 7–9, example 1 |
| `02-trunk.py` | the same VLANs on two switches, joined by one cable: the trunk, with the 802.1Q tags | 10–11, examples 2 and 3 |
| `03-router_on_a_stick.py` | each VLAN is a subnet, a router on the trunk forwards between them | 12, example 4 |
| `04-trunk_performance.py` | 03 with real channels: the trunk is the bottleneck between the VLANs | – |
| `05-ovs_vlan.py` | the network of 02 with Open vSwitch: the VLAN is written on the port | – |

`buffer_link.py` is the link used by 04 ([12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md), step 13). The theory is in the slides of Chapter 6, 91–96.

Run the scripts from this folder, with `conda activate cn`. No controller. The commands to try are at the end of each script.

## The switch is a Linux machine

In the scripts 01–04 the switches are made with `addHost`, not `addSwitch`: `s1` is a Linux machine with many interfaces, and we build the switch inside it with the command `ip`. Two pieces are enough:

| Piece | Command | What it is |
|---|---|---|
| **bridge** | `ip link add brvlan10 type bridge` | a software switch; with `ip link set s1-eth0 master brvlan10` an interface becomes one of its ports |
| **VLAN interface** | `ip link add link s1-eth2 name s1-eth2.10 type vlan id 10` | a virtual interface on top of `s1-eth2`: what goes out gets tag 10, what comes in with tag 10 arrives here without the tag |

Old guides use other commands, for the same things:

| Old | New |
|---|---|
| `brctl addbr brvlan10` | `ip link add brvlan10 type bridge` |
| `brctl addif brvlan10 s1-eth0` | `ip link set s1-eth0 master brvlan10` |
| `vconfig add s1-eth2 10` | `ip link add link s1-eth2 name s1-eth2.10 type vlan id 10` |

## 1. Port-based VLANs

![Topology of 01](img/port_vlan.svg)

```bash
sudo "$CONDA_PREFIX/bin/python" 01-port_vlan.py
```

`brvlan10` and `brvlan20` are software: the Linux kernel creates them inside `s1`. The squares are the ports. One bridge for each VLAN, and each port attached to the bridge of its VLAN (the dashed lines):

```python
s1.cmd('ip link set s1-eth0 master brvlan10')    # h1 in VLAN 10
s1.cmd('ip link set s1-eth1 master brvlan20')    # h2 in VLAN 20
```

The two bridges have nothing in common: one physical switch works as two. The four hosts are in the **same subnet**, so `h1` thinks that `h2` is a neighbour. The script pings:

| Ping | VLANs | Result |
|---|---|---|
| `h1` → `h3` | 10 → 10 | works |
| `h2` → `h4` | 20 → 20 | works |
| `h1` → `h2` | 10 → 20 | `Destination Host Unreachable` |

The last one fails before any ping is sent: `h1` asks the MAC of 10.0.0.2 with ARP, the request stays in VLAN 10, and nobody answers.

```
containernet> s1 bridge link
containernet> s1 bridge fdb show br brvlan10 dynamic
containernet> h1 ip neigh
```

`bridge link` shows each port with its bridge (`master brvlan10`). `bridge fdb` is the MAC table of VLAN 10, only with the hosts of VLAN 10: each VLAN has its own. `ip neigh` shows `10.0.0.2 ... FAILED`.

**Move a user.** `h2` changes office, or department: one command, no cable touched.

```
containernet> s1 ip link set s1-eth1 master brvlan10
containernet> h1 ping -c 3 10.0.0.2
containernet> h2 ping -c 3 10.0.0.4
```

Now `h2` reaches `h1`, and no longer `h4`.

## 2. The trunk between two switches

![Topology of 02](img/trunk.svg)

Inside each switch there are two bridges, one per VLAN. The dashed lines show which interfaces are in each bridge; the cables are the solid lines.

```bash
sudo "$CONDA_PREFIX/bin/python" 02-trunk.py
```

The hosts of each VLAN are now on two switches. One cable per VLAN would work, but it takes a port per VLAN on each switch. A **trunk** is one cable for all the VLANs. But then `s2` receives frames of both on the same port, `s2-eth2`: how does it know the VLAN of each one? The frame must say it, with a **tag**.

### How to make a trunk

Follow VLAN 10 only, from `h1` to `h3`:

![VLAN 10 through the trunk](img/trunk_vlan10.svg)

Read it from left to right. `s1-eth2.10` writes the tag, `s2-eth2.10` takes it away: the tag exists only between these two. The reply of `h3` takes the same path backwards, and the two swap their jobs.

On `s1`, three steps:

```python
# 1. a VLAN interface on the trunk port: it adds and removes tag 10
s1.cmd('ip link add link s1-eth2 name s1-eth2.10 type vlan id 10')
s1.cmd('ip link set s1-eth2.10 up')
# 2. the bridge of VLAN 10
s1.cmd('ip link add brvlan10 type bridge')
s1.cmd('ip link set brvlan10 up')
# 3. in the bridge: the port of the host and the VLAN interface of the trunk
s1.cmd('ip link set s1-eth0 master brvlan10')
s1.cmd('ip link set s1-eth2.10 master brvlan10')
```

- In the bridge goes **`s1-eth2.10`, not `s1-eth2`**: the physical port belongs to all the VLANs, `s1-eth2.10` only to VLAN 10.
- The **same steps on `s2`**, with the **same number** (`id 10`). The names of the bridges and of the interfaces are local to each switch; only the number travels in the frame.
- For VLAN 20, the same again: `s1-eth2.20` with `id 20`, in `brvlan20`. The cable is always one.

So there are two kinds of port:

| Port | Connects | Frames | Here |
|---|---|---|---|
| **access** | a host | of one VLAN, without tag: the host knows nothing about VLANs | `eth0`, `eth1` |
| **trunk** | another switch, or a router | of many VLANs, with the tag | `eth2` |

### The 802.1Q tag

![The 802.1Q frame](img/frame_8021q.svg)

The tag is 4 bytes, between the source MAC and the type: `0x8100` says "this frame has a tag", then the **VLAN ID**, 12 bits. See it with `tcpdump -e`, which prints the Ethernet header:

```
containernet> h1 ping 10.0.0.3 > /dev/null &
containernet> s1 tcpdump -n -e -c 4 -i s1-eth2 icmp
containernet> s1 tcpdump -n -e -c 4 -i s1-eth0 icmp
containernet> h1 kill %ping
```

On the trunk (`s1-eth2`), then on the port of `h1` (`s1-eth0`), without the MAC addresses:

```
ethertype 802.1Q (0x8100), length 102: vlan 10, p 0, ethertype IPv4 (0x0800), 10.0.0.1 > 10.0.0.3: ICMP echo request
ethertype IPv4 (0x0800), length 98: 10.0.0.1 > 10.0.0.3: ICMP echo request
```

The same ping: 102 bytes on the trunk, 98 at the host. The difference is the tag.

## 3. Routing between VLANs

![Topology of 03](img/router_on_a_stick.svg)

The dashed lines inside `s1` and `r1` are not cables: they show the configuration. The cables are five: one per host, and the trunk.

```bash
sudo "$CONDA_PREFIX/bin/python" 03-router_on_a_stick.py
```

Two VLANs are two separate LANs: to go from one to the other a **router** is needed, as between two switches with no cable between them. So each VLAN gets its subnet (10.0.10.0/24 and 10.0.20.0/24), and the hosts a default gateway.

The router could have one cable per VLAN. Here it has only one, a trunk, and a VLAN interface for each VLAN, as on the switch. This is the **router on a stick**:

```python
r1.cmd('ip link add link r1-eth0 name r1-eth0.10 type vlan id 10')
r1.cmd('ip addr add 10.0.10.254/24 dev r1-eth0.10')    # gateway of VLAN 10
```

On `r1` there is no bridge: the VLAN interfaces have an IP address, and `r1` forwards at layer 3. Its table has one connected row per VLAN:

```
10.0.10.0/24 dev r1-eth0.10 proto kernel scope link src 10.0.10.254
10.0.20.0/24 dev r1-eth0.20 proto kernel scope link src 10.0.20.254
```

`h1` → `h2` (same VLAN) has `ttl=64`: the frames stay in `s1`. `h1` → `h3` has `ttl=63`: one router crossed. On the trunk each packet passes **twice**:

```
containernet> h1 ping 10.0.20.1 > /dev/null &
containernet> r1 tcpdump -n -e -c 4 -i r1-eth0 icmp
containernet> h1 kill %ping
```

```
vlan 10, ... 10.0.10.1 > 10.0.20.1: ICMP echo request      s1 -> r1
vlan 20, ... 10.0.10.1 > 10.0.20.1: ICMP echo request      r1 -> s1
vlan 20, ... 10.0.20.1 > 10.0.10.1: ICMP echo reply        s1 -> r1
vlan 10, ... 10.0.20.1 > 10.0.10.1: ICMP echo reply        r1 -> s1
```

The IP addresses do not change, the VLAN does: the router takes the packet from one VLAN and puts it in the other. It is also the place to decide **who can talk to whom**, with a firewall ([12_4_MIDDLEBOX](../12_4_MIDDLEBOX/)).

## 4. The trunk is shared

```bash
sudo "$CONDA_PREFIX/bin/python" 04-trunk_performance.py
```

The network of 03 with `BufferLink`: the hosts at 1 Gbit/s and 1 ms, the trunk at **100 Mbit/s and 10 ms**, buffers of 400 packets. The script measures with ping and iperf (10 s each):

| Path | Links crossed (each way) | RTT expected | TCP measured |
|---|---|---|---|
| `h1` → `h2`, same VLAN | 2 of the hosts | 2 × 2 = 4 ms | ~950 Mbit/s |
| `h1` → `h3`, between VLANs | 2 of the hosts + the trunk twice | 2 × (2 + 20) = 44 ms | ~80 Mbit/s |

The first ping takes longer: it waits for ARP too. The TCP values change a little at each run.

`h1` and `h3` are on the same switch, but their traffic goes up to the router and back: the speed is that of the trunk. It crosses it twice, but once in each direction, and the link is full duplex: the limit is 100 Mbit/s, not 50. The average of 10 s is lower, because it includes the start of TCP.

**Two flows.** `h1` sends to `h3` and `h4` together:

```
containernet> h1 iperf -s > /dev/null &
containernet> h3 iperf -c 10.0.10.1 -R -t 20 > /tmp/h3.log &
containernet> h4 iperf -c 10.0.10.1 -R -t 20
containernet> h3 cat /tmp/h3.log
containernet> s1 tc -s qdisc show dev s1-eth4
```

The **sum** is about 90 Mbit/s: all the traffic between VLANs shares the trunk. In 20 s the two parts may be different (we measured 30 and 61). The packets are dropped (`dropped`, in the `pfifo` row) by `s1` in the buffer of `s1-eth4`, where 1 Gbit/s enters 100 Mbit/s.

This is why real networks use a faster trunk, or a **layer 3 switch**: switch and router in the same box, with no cable in between.

## 5. The same VLANs with Open vSwitch

```bash
sudo "$CONDA_PREFIX/bin/python" 05-ovs_vlan.py
```

The network of 02, with the same hosts and addresses, but the switches are `OVSBridge`, as in 12_3 and 12_4. There is **one** bridge for each switch, and the VLAN is a property of the **port**, as on a real switch:

```python
s1.cmd('ovs-vsctl set port s1-eth1 tag=10')          # access port, VLAN 10
s1.cmd('ovs-vsctl set port s1-eth2 tag=20')          # access port, VLAN 20
s1.cmd('ovs-vsctl set port s1-eth3 trunks=10,20')    # trunk, VLANs 10 and 20
```

| | Linux bridges (02) | Open vSwitch (05) |
|---|---|---|
| access port | `s1-eth0` in the bridge `brvlan10` | `tag=10` on the port |
| trunk | `s1-eth2.10` in `brvlan10`, `s1-eth2.20` in `brvlan20` | `trunks=10,20` on the port |
| bridges in each switch | one per VLAN | one |
| MAC table | one per bridge | one, with the column `VLAN` |

With `addSwitch` the ports start from `eth1`, not `eth0`: here the trunk is `s1-eth3`. The commands go after `net.start()`, which creates the OVS switches.

```
containernet> sh ovs-vsctl show
containernet> sh ovs-appctl fdb/show s1
containernet> h1 ping 10.0.0.3 > /dev/null &
containernet> sh tcpdump -n -e -c 4 -i s1-eth3 icmp
containernet> sh tcpdump -n -e -c 4 -i s1-eth1 icmp
containernet> h1 kill %ping
```

`fdb/show` prints one table for both VLANs. Port 3 is the trunk: the MACs of `h3` and `h4` are both behind it, each in its VLAN:

```
 port  VLAN  MAC                Age
    1    10  2e:f1:2e:23:dd:fb    1      h1
    3    10  1e:3c:6d:a5:aa:9f    1      h3
    2    20  2e:ea:d0:d5:5e:85    0      h2
    3    20  56:3a:48:13:8c:7e    0      h4
```

To move `h2` to VLAN 10: `sh ovs-vsctl set port s1-eth2 tag=10`. Now it reaches `h1`, and no longer `h4`.

On the cable nothing changes: the trunk carries the same 802.1Q frames as in 02, `vlan 10` and 102 bytes, and the port of `h1` the frames without tag. A switch with Linux bridges and one with OVS can share a trunk: what they have in common is the tag.

## Exercises

1. In 01, how many hosts receive the ARP request of `h1` for 10.0.0.2? And with a single bridge for all the ports?
2. In 02, `h1` pings 10.0.0.4 (`h1 ping 10.0.0.4 > /dev/null &`). Does the ARP request reach `s2`? Which host sees it? Check with `h3 timeout 4 tcpdump -n -i h3-eth0 arp`, then the same on `h4`.
3. In 02, put a wrong number on one side of the trunk:
   ```
   s2 ip link del s2-eth2.10
   s2 ip link add link s2-eth2 name s2-eth2.30 type vlan id 30
   s2 ip link set s2-eth2.30 up
   s2 ip link set s2-eth2.30 master brvlan10
   ```
   Does `h1` reach `h3`? And `h2` reach `h4`? Why?
4. In 02, add VLAN 30 with a host on each switch. How many new cables between `s1` and `s2`?
5. In 03, turn off the forwarding (`r1 sysctl -w net.ipv4.ip_forward=0`). Does `h1` reach `h3`? And 10.0.20.254, the address of `r1` in VLAN 20?
6. How many VLANs can a trunk carry, with a 12-bit VLAN ID?
7. In 04, `h1` sends to `h3` and, at the same time, `h3` sends to `h1`. The link is full duplex: does each flow get 100 Mbit/s?

<details>
<summary>Solutions</summary>

1. One, `h3`: the broadcast stays in VLAN 10. With a single bridge three: `h2`, `h3`, `h4`.
2. Yes: `s1` sends it on the trunk with tag 10, `s2` delivers it in its VLAN 10. `h3` sees it (`Request who-has 10.0.0.4 tell 10.0.0.1`), `h4` does not. A VLAN is one broadcast domain, even over many switches.
3. `h1` does not reach `h3`: its frames arrive at `s2` with tag 10, and `s2` has no interface for 10 any more, so it drops them. `brvlan10` has the same name on both switches, but the name does not count: only the number in the tag does. `h2` still reaches `h4`: VLAN 20 is not touched.
4. None. On each switch: a link to the new host, `eth2.30` with `id 30`, a bridge `brvlan30` with the two interfaces.
   ```python
   h5 = net.addHost('h5', ip=None)
   net.addLink(h5, s1)    # s1-eth3, after the other links of s1
   s1.cmd('ip link add link s1-eth2 name s1-eth2.30 type vlan id 30')
   s1.cmd('ip link set s1-eth2.30 up')
   s1.cmd('ip link add brvlan30 type bridge')
   s1.cmd('ip link set s1-eth3 master brvlan30')
   s1.cmd('ip link set s1-eth2.30 master brvlan30')
   s1.cmd('ip link set brvlan30 up')
   h5.cmd('ip addr add 10.0.0.5/24 dev h5-eth0')
   ```
   The same on `s2` with `h6`, 10.0.0.6.
5. `h1` does not reach `h3`. It reaches 10.0.20.254: that packet is for `r1` itself, there is nothing to forward.
6. 2<sup>12</sup> = 4096 numbers; 0 and 4095 are reserved: 4094 VLANs.
7. No. Each flow uses **both** directions of the trunk: up to `r1` in one VLAN, down to `s1` in the other. The two flows share the same 100 Mbit/s, as two flows in the same direction. Start `iperf -s` on both hosts and try:
   ```
   h1 iperf -s > /dev/null &
   h3 iperf -s > /dev/null &
   h3 iperf -c 10.0.10.1 -R -t 15 > /tmp/h3.log &
   h1 iperf -c 10.0.20.1 -R -t 15
   h3 cat /tmp/h3.log
   ```
   We measured 69 and 13 Mbit/s: about 80 in total.

</details>
