"""PlatformIO's generic 4m3m link limit does not reserve the MSHI region."""
Import("env")


def check_image(source, target, env):
    from pathlib import Path
    size = Path(str(target[0])).stat().st_size
    if size > 0xd4000:
        raise RuntimeError("P5 image overlaps content partition")
    print("P5 application: %d bytes, %d bytes free before content" % (size, 0xd4000-size))


env.AddPostAction("$BUILD_DIR/${PROGNAME}.bin", check_image)
