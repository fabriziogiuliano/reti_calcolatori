# BufferLink: a link like a real one, with the propagation delay and the
# buffer of the router kept apart.
#
# TCLink puts the delay and the queue in the same netem: the packets "in delay"
# take places of max_queue_size (see 05-chain-experiment.py). Here, on each
# interface of the link, three qdiscs in a row:
#
#   netem  delay, loss, limit 100000   the cable: holds the packets for the delay,
#                                       drops only at random (loss %, as in TCLink)
#   tbf    rate bw                     the line: sends at bw Mbit/s
#   pfifo  limit buffer                the buffer of the router: buffer packets, then drops
#
# Use: net.addLink(s1, s2, cls=BufferLink, bw=10, delay='10ms', buffer=10)
#      net.addLink(s1, s2, cls=BufferLink, bw=10, delay='10ms', buffer=10, loss=1)   1% random loss
# buffer = packets of the buffer of each output port. Do not pass max_queue_size:
# it belongs to TCLink, and TCIntf would add its own netem.
# It also turns off TSO/GSO: one packet in the buffer = one TCP segment.
# Check it: tc -s qdisc show dev s1-eth2

from mininet.link import Link, TCIntf


class BufferIntf(TCIntf):

    def config(self, bw=10, delay='10ms', buffer=50, loss=0, **params):
        result = TCIntf.config(self, **params)    # IP, MAC, ...: as for a TCLink
        self.cmd('ethtool -K %s tso off gso off' % self)    # one packet = one TCP segment
        self.cmd('tc qdisc add dev %s root handle 1: netem delay %s loss %s%% limit 100000' % (self, delay, loss))
        # burst: the bytes tbf may send back to back. One packet (1540) is exact at 10 Mbit/s,
        # but at high speed tbf would need a timer every packet (12 us at 1 Gbit/s) and sends
        # much less than bw: give it at least 1 ms of traffic (125 KB at 1 Gbit/s)
        burst = max(1540, int(bw * 1e6 / 8 / 1000))
        self.cmd('tc qdisc add dev %s parent 1:1 handle 2: tbf rate %smbit burst %d limit 1000000' % (self, bw, burst))
        self.cmd('tc qdisc add dev %s parent 2:1 handle 3: pfifo limit %d' % (self, buffer))
        return result


class BufferLink(Link):

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('cls1', BufferIntf)
        kwargs.setdefault('cls2', BufferIntf)
        Link.__init__(self, *args, **kwargs)
