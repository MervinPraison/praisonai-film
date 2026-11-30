"""H.264 in MP4 with ffmpeg/libx264: the default encoder (bin/render's encode). crf 0 is lossless (tests compare pixels)."""
import os
import subprocess

from render.base import FrameEncoder


class X264(FrameEncoder):
    ext = ".mp4"

    def __init__(self, crf=16):
        self.crf = int(crf)

    def params(self):
        return {"codec": "libx264", "crf": self.crf, "pix_fmt": "yuv420p"}

    def ffmpeg_args(self):
        return ["-c:v", "libx264", "-crf", str(self.crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart"]

    def encode(self, png_dir, fps, out):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(str(png_dir), "f%05d.png"),
                        *self.ffmpeg_args(), str(out)], check=True)


def plugin(opts):
    return X264(opts.get("crf", 16))
