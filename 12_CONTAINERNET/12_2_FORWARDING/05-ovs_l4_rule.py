from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# Generalized forwarding: s1 is a normal switch (OVSBridge, as in 12_0)
# plus ONE rule on the layer 4 protocol: UDP is dropped.
net = Mininet(controller=None)

# 1. Devices (ip=None: no address yet)
h1 = net.addHost('h1', ip=None)
h2 = net.addHost('h2', ip=None)
s1 = net.addSwitch('s1', cls=OVSBridge)

# 2. Physical links
net.addLink(h1, s1)    # h1-eth0 - port 1
net.addLink(h2, s1)    # h2-eth0 - port 2

net.start()

# 3. IP configuration of each host: same network
h1.cmd('ip addr add 10.0.0.1/24 dev h1-eth0')
h2.cmd('ip addr add 10.0.0.2/24 dev h2-eth0')

# 4. The table of s1 already has priority=0,actions=NORMAL: forward as a
# normal switch. One rule more, with a higher priority, on layer 4:
# UDP (udp = ip,nw_proto=17) is dropped, everything else passes.
# s1.dpctl('add-flow', '<rule>') runs: ovs-ofctl add-flow s1 '<rule>'
# (in the CLI the same command is: sh ovs-ofctl add-flow s1 '<rule>';
#  to remove this rule: sh ovs-ofctl del-flows s1 udp)
s1.dpctl('add-flow', 'priority=100,udp,actions=drop')

# Try:
#   sh ovs-ofctl dump-flows s1
#   h1 ping -c1 10.0.0.2               (ICMP: passes)
#   sh ovs-appctl fdb/show s1          (MAC table learned by NORMAL)
#   h2 iperf -s &
#   h1 iperf -c 10.0.0.2 -t 3          (TCP: passes)
#   h2 kill %iperf
#   h2 iperf -s -u &
#   h1 iperf -u -c 10.0.0.2 -t 3       (UDP: dropped)
#   h2 kill %iperf
CLI(net)
net.stop()
