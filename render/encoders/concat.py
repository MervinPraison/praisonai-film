"""Join clips with ffmpeg's concat demuxer: stream copy when every clip has the same codec parameters (no re-encode),
otherwise one re-encode with the frame encoder's arguments."""
import os
import subprocess
import tempfile

from render.base import Joiner, probe


class Concat(Joiner):
    def join(self, clips, out, encoder):
        same = len({tuple(sorted(probe(c).items())) for c in clips}) == 1 and len({os.path.splitext(str(c))[1] for c in clips}) == 1
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
            for c in clips:
                fh.write("file '" + os.path.abspath(c).replace("'", "'\\''") + "'\n")
            lst = fh.name
        try:
            if same:
                args = ["-c", "copy", "-movflags", "+faststart"]
            elif encoder.ffmpeg_args():
                args = encoder.ffmpeg_args()
            else:
                raise RuntimeError(f"clips differ and encoder {encoder.name} cannot re-encode: join by hand")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, *args, str(out)], check=True)
        finally:
            os.unlink(lst)
        return "copy" if same else "re-encode"


def plugin(opts):
    return Concat()
