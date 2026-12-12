"""The arithmetic three groups of dat readers each wrote out for themselves.

`rotate` and `multiply` are System.Numerics' Vector3.Transform(v, q) and
Quaternion.Multiply(a, b), quaternions as (w, x, y, z). `compressed` is
ReadCompressedUInt32 (BinaryReaderExtensions.cs): 1, 2 or 4 bytes by the top bits of
the first, for any reader with `u8(what)` and `u16(what)`; each reader takes it as a
method (`compressed = datmath.compressed`) and keeps its own error.

The order of every operation is the one the three copies shared. A different order is
a different float (placement origins are kept to full precision), so it is not tidied.
"""


def rotate(q, v):
    """Rotate vector v by quaternion q = (w, x, y, z): Vector3.Transform(v, q)."""
    w, x, y, z = q
    vx, vy, vz = v
    # t = 2 * cross(q.xyz, v); v' = v + w * t + cross(q.xyz, t)
    tx = 2 * (y * vz - z * vy)
    ty = 2 * (z * vx - x * vz)
    tz = 2 * (x * vy - y * vx)
    return (vx + w * tx + (y * tz - z * ty),
            vy + w * ty + (z * tx - x * tz),
            vz + w * tz + (x * ty - y * tx))


def multiply(a, b):
    """Quaternion.Multiply(a, b), (w, x, y, z)."""
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def compressed(self, what):
    """ReadCompressedUInt32: 1, 2 or 4 bytes, by the top bits of the first."""
    b0 = self.u8(what)
    if not b0 & 0x80:
        return b0
    b1 = self.u8(what)
    if not b0 & 0x40:
        return ((b0 & 0x7F) << 8) | b1
    s = self.u16(what)
    return ((((b0 & 0x3F) << 8) | b1) << 16) | s
