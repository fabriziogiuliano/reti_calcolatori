from mininet.net import Mininet
from mininet.node import Controller, RemoteController, OVSKernelSwitch, UserSwitch
from mininet.cli import CLI
from mininet.log import setLogLevel, info
from mininet.topo import Topo

from buffer_link import BufferLink

#guide here: https://osrg.github.io/ryu-book/en/html/rest_router.html

class MyTopology(Topo):
    def __init__(self):
        # Initialize topology
        Topo.__init__(self)


        # Add hosts
        h1 = self.addHost('h1', ip='10.1.1.1/24')
        h2 = self.addHost('h2', ip='192.168.1.2/24')


        # Add switches
        s1 = self.addSwitch('s1')
        s2 = self.addSwitch('s2')

        # Add links: BufferLink (buffer_link.py) = bandwidth, propagation delay and
        # buffer of the output port kept apart; buffer in packets, in each direction
        self.addLink(h1, s1, cls=BufferLink, bw=100, delay="2ms", buffer=20)
        self.addLink(s1, s2, cls=BufferLink, bw=100, delay="5ms", buffer=20)
        self.addLink(s2, h2, cls=BufferLink, bw=100, delay="2ms", buffer=20)

def topology():
    net = Mininet(controller=RemoteController, switch=OVSKernelSwitch, autoSetMacs=True, topo=MyTopology())

    # Add controller
    #c0 = net.addController('c0', controller=RemoteController, ip='127.0.0.1', port=6633)
    c0 = RemoteController('c0', ip='127.0.0.1', port=6653, protocols="OpenFlow13")

    c0.start()
    info('*** Starting network\n')
    net.start()
    net.get("h1").cmd("ip route add default via 10.1.1.254")
    net.get("h2").cmd("ip route add default via 192.168.1.254")

    net.get("s1").cmd("ovs-vsctl set Bridge s1 protocols=OpenFlow13")
    net.get("s2").cmd("ovs-vsctl set Bridge s2 protocols=OpenFlow13")

    info(c0.cmd('curl -X POST -d \'{"address":"10.1.1.254/24"}\' http://localhost:8080/router/0000000000000001'))
    info(c0.cmd('curl -X POST -d \'{"address":"200.0.0.254/24"}\' http://localhost:8080/router/0000000000000001'))
    info(c0.cmd('curl -X POST -d \'{"address":"200.0.0.253/24"}\' http://localhost:8080/router/0000000000000002'))
    info(c0.cmd('curl -X POST -d \'{"address":"192.168.1.254/24"}\' http://localhost:8080/router/0000000000000002'))

    info(c0.cmd('curl -X POST -d \'{"gateway": "200.0.0.253"}\' http://localhost:8080/router/0000000000000001'))
    info(c0.cmd('curl -X POST -d \'{"gateway": "200.0.0.254"}\' http://localhost:8080/router/0000000000000002'))

    # Speed tests, by hand at the containernet> prompt:
    #   h2 ping -c3 10.1.1.1                          (ttl=62: two routers crossed)
    #   h2 iperf -s &
    #   h1 iperf -c 192.168.1.2 -R -i 1 -t 10         (TCP h2 -> h1, measured at the receiver h1)
    #   h1 iperf -s -u -p 5002 &
    #   h2 iperf -c 10.1.1.1 -u -p 5002 -i 1 -t 10 -b 1M   (UDP: the Server Report counts the losses)
    #   sh ovs-ofctl -O OpenFlow13 dump-flows s1      (n_packets of the routes, priority=100)
    #   sh tc -s qdisc show dev s1-eth2               (sent and dropped by the buffer of s1)
    info('*** Running CLI\n')
    CLI(net)

    info('*** Stopping network\n')
    net.stop()

if __name__ == '__main__':
    setLogLevel('info')
    topology()

