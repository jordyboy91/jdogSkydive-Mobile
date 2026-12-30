import unittest
from windows.host import H264Capture, private_ipv4

# Small platform-independent checks for the Windows host protocol helpers.
class WindowsHostUnitTests(unittest.TestCase):
    def test_private_ipv4_accepts_rfc1918(self):
        for address in ("10.0.0.8", "172.16.4.2", "192.168.1.20"):
            with self.subTest(address=address):
                self.assertTrue(private_ipv4(address))

    def test_private_ipv4_rejects_public_and_non_lan(self):
        for address in ("8.8.8.8", "127.0.0.1", "169.254.1.2", "100.64.0.5", "not-an-ip"):
            with self.subTest(address=address):
                self.assertFalse(private_ipv4(address))

    def test_aud_is_removed_before_android_media_codec(self):
        frame = (
            b"\x00\x00\x00\x01\x09\xf0"
            b"\x00\x00\x00\x01\x67\x42"
            b"\x00\x00\x00\x01\x68\xce"
            b"\x00\x00\x00\x01\x65\x88"
        )
        stripped = H264Capture.strip_aud(frame)
        self.assertEqual(stripped[:5], b"\x00\x00\x00\x01\x67")

    def test_annex_b_parser_finds_three_and_four_byte_prefixes(self):
        stream = (
            b"\x00\x00\x00\x01\x09\xf0"
            b"\x00\x00\x01\x65\x88"
            b"\x00\x00\x00\x01\x09\xf0"
        )
        self.assertEqual([p for p, _ in H264Capture.starts(stream)], [0, 6, 11])

if __name__ == "__main__":
    unittest.main()
