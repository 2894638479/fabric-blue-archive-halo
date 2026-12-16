import io
import unittest

import widener


TINY = b"""tiny\t2\t0\tintermediary\tnamed
c\tnet/minecraft/class_1\tnet/minecraft/Renderer
\tf\tLnet/minecraft/class_2;\tfield_1\tstate
\tm\t(I)V\tmethod_1\tdraw
\tm\t([Lnet/minecraft/class_2;Ljava/lang/String;)V\tmethod_2\tdraw
c\tnet/minecraft/class_2\tnet/minecraft/State
\tm\t(I)V\tmethod_3\tdraw
"""


class WidenerTests(unittest.TestCase):
    def test_remap_by_owner_and_descriptor(self):
        source = b"""accessWidener v2 named
            # The referenced type can occur later in the mapping file.
            accessible class net/minecraft/Renderer
            mutable field net/minecraft/Renderer state Lnet/minecraft/State;
            accessible method net/minecraft/Renderer draw ([Lnet/minecraft/State;Ljava/lang/String;)V
            accessible method net/minecraft/Renderer draw (I)V
            accessible method net/minecraft/State <init> (I)V
        """
        entries = widener.rows(source, "named")
        self.assertEqual(entries, widener.rows(source.replace(b"\n", b" # trailing comment\r\n"), "named"))
        self.assertEqual(list(widener.remap(entries, io.BytesIO(TINY))), [
            ["accessible", "class", "net/minecraft/class_1"],
            ["mutable", "field", "net/minecraft/class_1", "field_1", "Lnet/minecraft/class_2;"],
            ["accessible", "method", "net/minecraft/class_1", "method_2",
             "([Lnet/minecraft/class_2;Ljava/lang/String;)V"],
            ["accessible", "method", "net/minecraft/class_1", "method_1", "(I)V"],
            ["accessible", "method", "net/minecraft/class_2", "<init>", "(I)V"],
        ])

    def test_no_fallback_to_different_overload_or_mapping(self):
        entries = [["accessible", "method", "net/minecraft/Renderer", "draw", "(J)V"]]
        with self.assertRaises(KeyError):
            list(widener.remap(entries, io.BytesIO(TINY)))
        with self.assertRaisesRegex(ValueError, "Tiny v2"):
            list(widener.remap(entries, io.BytesIO(b"tiny\t2\t0\tnamed\tintermediary\n")))

    def test_reject_incomplete_rules(self):
        for rule in [b"", b"accessible", b"accessible class", b"accessible method net/minecraft/Renderer draw"]:
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                widener.rows(b"accessWidener v2 named\n" + rule, "named")


if __name__ == "__main__":
    unittest.main()
