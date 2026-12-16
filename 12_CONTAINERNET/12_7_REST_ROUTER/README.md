# 12.7 REST router: an SDN router configured via REST

Two OpenFlow switches become IPv4 routers; the routing logic runs in an [os-ken](https://opendev.org/openstack/os-ken) controller, configured at runtime with a REST API.

![Topology](docs/img/topology.svg)

**Full documentation: [docs/](docs/README.md)** (concepts, step-by-step diagrams, flow rules, REST API, exercises).

## Quick start

Containernet installed as in [12_0_INSTALL](../12_0_INSTALL), then, once:

```bash
conda activate cn
pip install os-ken==4.2.2
```

From this folder, in two terminals with `cn` active:

```bash
python run_controller.py rest_router                    # terminal 1: the controller
sudo "$CONDA_PREFIX/bin/python" router_topology.py      # terminal 2: the network
```

At the `containernet>` prompt: `h1 ping -c3 h2`.

## Where are the IP addresses of the routers?

Not on the interfaces of `s1` and `s2`: `ip addr` does not show them. They are in the **memory of the controller**, which receives them from the `curl` requests in `router_topology.py`. With the controller running, ask it:

```bash
curl http://localhost:8080/router/all
```

## Does every packet pass through the controller?

**No, only the first ones.** When `h1` sends to `h2`:

1. `s1` has no rule for `192.168.1.2`: it sends the packet to the controller.
2. The controller chooses the next hop, and finds its MAC with ARP.
3. It forwards the packet and writes a rule on `s1`: change the MACs, TTL − 1, output port.
4. From now on `s1` applies the rule **alone**: the controller does not see these packets.

The same on `s2`, and for the replies. These still go to the controller:

| Packet | Why |
|---|---|
| the first ones to a new destination | there is no rule yet |
| ARP | the controller answers for the addresses of the routers |
| ping to a router, e.g. `10.1.1.254` | that address exists only in the controller |
| the first one after 60 s without traffic | unused rules expire |

See it: after `h1 ping -c5 h2`, `n_packets` in the rules with `priority=100` counts the packets forwarded without the controller.

```
containernet> sh ovs-ofctl -O OpenFlow13 dump-flows s1
```

The controller decides (**control plane**), the switch forwards (**data plane**). More in [How the router works](docs/03-how-the-router-works.md) and [The flow rules](docs/04-flow-rules.md).

## Files

| File | What it is |
|---|---|
| `rest_router.py` | the controller application (the router) |
| `run_controller.py` | starts os-ken applications |
| `router_topology.py` | the network, configured via REST, then the Mininet CLI |
| `buffer_link.py` | the `BufferLink` of the links: bandwidth, delay and buffer kept apart (see [12_1_PERFORMANCE](../12_1_PERFORMANCE/README.md), step 13) |
| `docs/` | the documentation |
