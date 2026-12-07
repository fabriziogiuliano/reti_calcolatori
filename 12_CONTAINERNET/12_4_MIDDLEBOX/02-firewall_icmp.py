from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# A firewall on the path between a client (h1) and a server (h2):
# s1 is a normal switch (OVSBridge) plus ONE rule that blocks a
# protocol: ICMP is dropped, so ping fails while TCP and UDP pass.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)

# 2. Physical links
net.addLink(h1, s1)    # h1-eth0 - port 1 (client)
net.addLink(h2, s1)    # h2-eth0 - port 2 (server)

net.start()

# 3. IP configuration of each host: same network
h1.cmd('ip addr add 10.0.0.1/24 dev h1-eth0')
h2.cmd('ip addr add 10.0.0.2/24 dev h2-eth0')

# 4. Firewall rule: icmp = ip,nw_proto=1, dropped.
# Priority 100 > 0 of the rule NORMAL: it is checked first.
s1.dpctl('add-flow', 'priority=100,icmp,actions=drop')

# Try:
#   sh ovs-ofctl dump-flows s1
#   h1 ping -c3 10.0.0.2               (ICMP: dropped)
#   h2 iperf -s &
#   h1 iperf -c 10.0.0.2 -t 3          (TCP: passes)
#   h2 kill %iperf
#   h2 iperf -s -u &
#   h1 iperf -u -c 10.0.0.2 -t 3       (UDP: passes)
#   h2 kill %iperf
#   sh ovs-ofctl dump-flows s1         (n_packets of the icmp rule)
CLI(net)
net.stop()
