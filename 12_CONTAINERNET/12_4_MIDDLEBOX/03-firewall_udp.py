from mininet.net import Mininet
from mininet.node import OVSBridge
from mininet.cli import CLI
from mininet.log import setLogLevel

setLogLevel('info')

# The firewall of 02, with another protocol blocked:
# UDP is dropped, so ping and TCP pass while UDP fails.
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

# 4. Firewall rule: udp = ip,nw_proto=17, dropped.
s1.dpctl('add-flow', 'priority=100,udp,actions=drop')

# Try:
#   sh ovs-ofctl dump-flows s1
#   h1 ping -c3 10.0.0.2               (ICMP: passes)
#   h2 iperf -s &
#   h1 iperf -c 10.0.0.2 -t 3          (TCP: passes)
#   h2 kill %iperf
#   h2 iperf -s -u &
#   h1 iperf -u -c 10.0.0.2 -t 3       (UDP: dropped)
#   h2 kill %iperf
#   sh ovs-ofctl dump-flows s1         (n_packets of the udp rule)
CLI(net)
net.stop()
