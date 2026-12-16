# 12.11 VLAN

Kurose & Ross: Ch. 6, Sec. 6.4.4 (Virtual Local Area Networks).

A **VLAN** (Virtual LAN) splits one physical switch into several separate LANs, by configuration, without changing the cables: a broadcast reaches only the hosts of its VLAN.

| Linux bridge | Open vSwitch | What it does |
|---|---|---|
| `01-port_vlan.py` | `02-ovs_port_vlan.py` | one switch, two VLANs |
| `03-trunk.py` | `04-ovs_trunk.py` | the same VLANs on two switches, joined by one cable: the trunk |
| `05-router_on_a_stick.py` | `06-ovs_router_on_a_stick.py` | a router forwards between the VLANs |
| `07-trunk_performance.py` | – | 05 with real channels: the trunk is the bottleneck |

Run the scripts from this folder, with `conda activate cn`:

```bash
sudo "$CONDA_PREFIX/bin/python" 01-port_vlan.py
```

The commands to try are at the end of each script. `buffer_link.py` is the link used by 07 ([12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md), step 13).

## Two ways to build the switch

Each network is built twice, with two different kernel modules. The idea is the same, as on a real switch: **one bridge per switch, and the VLAN written on the port**.

| | Linux bridge | Open vSwitch |
|---|---|---|
| Kernel module | `bridge` | `openvswitch` |
| `s1` is | a host: we create the bridge inside it | a switch (`OVSBridge`), already made |
| Port of a host (**access**) | `bridge vlan add dev s1-eth0 vid 10 pvid untagged` | `ovs-vsctl set port s1-eth1 tag=10` |
| Port with many VLANs (**trunk**) | `bridge vlan add dev s1-eth2 vid 10`, then `vid 20` | `ovs-vsctl set port s1-eth3 trunks=10,20` |
| See the ports | `s1 bridge vlan show` | `sh ovs-vsctl show` |
| MAC table | `s1 bridge fdb show br br0 dynamic` | `sh ovs-appctl fdb/show s1` |
| Ports start from | `eth0` | `eth1` |
| Choose it when | a plain switch is enough | you need OpenFlow rules or a controller |

`pvid`: a frame that comes in without tag goes in this VLAN. `untagged`: a frame of this VLAN goes out without tag.

The slides also show one bridge **per VLAN** (`brvlan10`, `brvlan20`). It works, but with many VLANs it is clumsy: one bridge and one sub-interface for each VLAN, on every switch.

## 1. Port-based VLANs (01, 02)

![Topology of 01](img/port_vlan.svg)

The four hosts are in the **same subnet**: only the VLANs keep them apart.

| Ping | VLANs | Result |
|---|---|---|
| `h1` → `h3` | 10 → 10 | works |
| `h2` → `h4` | 20 → 20 | works |
| `h1` → `h2` | 10 → 20 | `Destination Host Unreachable` |

In the last one `h1` asks the MAC of 10.0.0.2 with ARP, the request stays in VLAN 10, and nobody answers.

**Move a user.** Put `h2` in VLAN 10, without touching the cables. Now it reaches `h1`, and no longer `h4`:

```
containernet> s1 bridge vlan del dev s1-eth1 vid 20
containernet> s1 bridge vlan add dev s1-eth1 vid 10 pvid untagged
containernet> h1 ping -c 3 10.0.0.2
```

With Open vSwitch (02) the pings give the same results, and `h2` moves with `sh ovs-vsctl set port s1-eth2 tag=10`.

![Topology of 02](img/ovs_port_vlan.svg)

## 2. The trunk between two switches (03, 04)

![Topology of 03](img/trunk.svg)

One cable, the **trunk**, carries both VLANs. `s2` receives all the frames on the same port: to know the VLAN of each one, it reads the **802.1Q tag**, 4 bytes with the VLAN ID.

![The 802.1Q frame](img/frame_8021q.svg)

The tag exists only on the trunk. The hosts know nothing about VLANs:

![VLAN 10 through the trunk](img/trunk_vlan10.svg)

See it with `tcpdump -e`, on the trunk and then on the port of `h1`:

```
containernet> h1 ping 10.0.0.3 > /dev/null &
containernet> s1 tcpdump -n -e -c 4 -i s1-eth2 icmp
containernet> s1 tcpdump -n -e -c 4 -i s1-eth0 icmp
containernet> h1 kill %ping
```

```
ethertype 802.1Q (0x8100), length 102: vlan 10, p 0, ethertype IPv4 (0x0800), 10.0.0.1 > 10.0.0.3: ICMP echo request
ethertype IPv4 (0x0800), length 98: 10.0.0.1 > 10.0.0.3: ICMP echo request
```

The same ping: 102 bytes on the trunk, 98 at the host. The difference is the tag.

With Open vSwitch (04) the trunk is `s1-eth3`, and the frames on the cable are the same:

![Topology of 04](img/ovs_trunk.svg)

## 3. Routing between VLANs (05, 06)

![Topology of 05](img/router_on_a_stick.svg)

Two VLANs are two separate LANs: to go from one to the other a **router** is needed. Each VLAN gets its subnet, and `r1` is the gateway of both. One cable is enough, a trunk: this is the **router on a stick**. On `r1` each VLAN has a sub-interface, with its IP address:

```python
r1.cmd('ip link add link r1-eth0 name r1-eth0.10 type vlan id 10')
r1.cmd('ip addr add 10.0.10.254/24 dev r1-eth0.10')    # gateway of VLAN 10
```

`h1` → `h2` (same VLAN) has `ttl=64`; `h1` → `h3` has `ttl=63`: one router crossed. On the trunk each packet passes **twice**, with the same IP addresses and a different VLAN:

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

With Open vSwitch (06) only `s1` changes. `r1` does not notice: it only sees the tags.

![Topology of 06](img/ovs_router_on_a_stick.svg)

## 4. The trunk is shared (07)

The network of 05, with the hosts at 1 Gbit/s and 1 ms, the trunk at **100 Mbit/s and 10 ms**:

| Path | RTT expected | TCP measured |
|---|---|---|
| `h1` → `h2`, same VLAN | 2 × 2 = 4 ms | ~950 Mbit/s |
| `h1` → `h3`, between VLANs | 2 × (2 + 20) = 44 ms | ~80 Mbit/s |

`h1` and `h3` are on the same switch, but their traffic goes up to the router and back. All the traffic between VLANs shares the trunk: with two flows together the **sum** is still about 90 Mbit/s (commands at the end of the script).

This is why real networks use a faster trunk, or a **layer 3 switch**: switch and router in the same box.

## Exercises

1. In 01, how many hosts receive the ARP request of `h1` for 10.0.0.2? And if all the ports were in the same VLAN?
2. In 03, `h1` pings 10.0.0.4. Does the ARP request reach `s2`? Which host sees it? Check with `h3 timeout 4 tcpdump -n -i h3-eth0 arp`, then the same on `h4`.
3. In 03, put a wrong number on one side of the trunk:
   ```
   s2 bridge vlan del dev s2-eth2 vid 10
   s2 bridge vlan add dev s2-eth2 vid 30
   ```
   Does `h1` reach `h3`? And `h2` reach `h4`? Why?
4. In 03, add VLAN 30 with a host on each switch. How many new cables between `s1` and `s2`?
5. In 05, turn off the forwarding (`r1 sysctl -w net.ipv4.ip_forward=0`). Does `h1` reach `h3`? And 10.0.20.254, the address of `r1` in VLAN 20?

<details>
<summary>Solutions</summary>

1. One, `h3`. With a single VLAN three: `h2`, `h3`, `h4`.
2. Yes: it crosses the trunk with tag 10. `h3` sees it, `h4` does not. A VLAN is one broadcast domain, even over many switches.
3. `h1` does not reach `h3`: its frames arrive with tag 10, and `s2-eth2` is not in VLAN 10 any more. `h2` still reaches `h4`: VLAN 20 is not touched.
4. None. On `s1`, and in the same way on `s2` with `h6`, 10.0.0.6:
   ```python
   h5 = net.addHost('h5', ip=None)
   net.addLink(h5, s1)    # s1-eth3, after the other links of s1
   s1.cmd('ip link set s1-eth3 master br0')
   s1.cmd('bridge vlan add dev s1-eth3 vid 30 pvid untagged')
   s1.cmd('bridge vlan add dev s1-eth2 vid 30')    # on the trunk
   h5.cmd('ip addr add 10.0.0.5/24 dev h5-eth0')
   ```
5. `h1` does not reach `h3`. It reaches 10.0.20.254: that packet is for `r1` itself, there is nothing to forward.

</details>
