#!/usr/bin/env python3
"""One fixed DNS A response, for a disposable VM test only."""
import socket
import struct

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(15)
sock.bind(('127.0.0.1', 53))
print('SYNTHETIC_DNS_LISTENING', flush=True)
question = b'\x07example\x04test\x00\x00\x01\x00\x01'
while True:
    data, peer = sock.recvfrom(4096)
    if len(data) >= 12 + len(question) and data[12:12 + len(question)].lower() == question:
        break
header = data[:2] + struct.pack('!HHHHH', 0x8180, 1, 1, 0, 0)
answer = b'\xc0\x0c' + struct.pack('!HHIH', 1, 1, 0, 4) + socket.inet_aton('192.0.2.42')
sock.sendto(header + data[12:12 + len(question)] + answer, peer)
print('SYNTHETIC_DNS_RESPONSE_SENT', flush=True)
