"""Replay an interrupted 320x100 GIF through A2IMG with cc65 and sim65."""
from pathlib import Path
import subprocess
import sys
import tempfile

from PIL import Image

APP = Path(__file__).resolve().parents[1]

HARNESS = r'''
#include <stdio.h>
uint8_t *net_data_ptr, net_closed, aux_val, ip65_error;
uint16_t net_data_len, net_out_len, aux_dst, aux_len;
static FILE *input, *pixels;
static unsigned long stop;
static char response[100];
static uint8_t buf[256], attempts, mode;

void __fastcall__ aux_copy(const uint8_t *src)
{
    if (aux_len == IMG_W) {
        fseek(pixels, aux_dst - 0x2000U, SEEK_SET);
        fwrite(src, 1, aux_len, pixels);
    }
}
void aux_fill(void) {}
uint8_t __fastcall__ net_resolve(const char *host) { (void)host; return 0; }
uint8_t __fastcall__ net_connect(uint16_t port) { (void)port; return 0; }
void net_close(void) {}
char *__fastcall__ ip65_strerror(uint8_t e) { (void)e; return ""; }
uint8_t __fastcall__ net_send(const uint8_t *p)
{
    char *h = "HTTP/1.1 200 OK\r\n\r\n";
    ++attempts;
    req[net_out_len] = 0;
    if (attempts > 1) {
        if (!strstr((char *)p, "Range: bytes=5576-\r\n")) exit(8);
        if (mode != 1) {
            fseek(input, 0, SEEK_END);
            sprintf(response, "HTTP/1.1 206 Partial Content\r\n"
                    "Content-Range: bytes %u-%ld/%ld\r\n\r\n",
                    mode == 2 ? 55760U : 5576U, ftell(input)-1, ftell(input));
            fseek(input, 5576L, SEEK_SET);
            h = response;
        }
    }
    while (*h) {
        net_data_ptr = (uint8_t *)h++;
        net_data_len = 1;
        img_feed();
    }
    return 0;
}
void net_poll(void)
{
    if (received == stop && (attempts == 1 || mode == 3)) {
        net_closed = 1;
        return;
    }
    net_data_ptr = buf;
    net_data_len = fread(buf, 1, attempts == 1 && stop - received < 256 ?
                          (uint16_t)(stop - received) : 256, input);
    if (!net_data_len) net_closed = 1;
    else img_feed();
}
int main(void)
{
    uint8_t ok;
    strcpy(url, DEFAULT_URL);
    for (mode = 0; mode < 5; ++mode) {
        stop = mode == 4 ? 65535UL : 5576UL;
        attempts = 0;
        input = fopen("input.gif", "rb");
        pixels = fopen(mode ? "other.bin" : "pixels.bin", "wb");
        ok = fetch();
        fclose(input);
        fclose(pixels);
        printf("mode %u, attempts %u, rows %u, bytes %lu, %s\n",
               mode, attempts, rows_done, received, err_msg ? err_msg : "OK");
        if (ok != (mode == 0 || mode == 4) ||
            attempts != (mode == 4 ? 1 : mode == 3 ? 13 : 2)) return 1;
    }
    return 0;
}
'''

def test_resume(image_path=None):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if image_path is not None:
            data = Path(image_path).read_bytes()
        else:
            import random
            im = Image.frombytes("P", (320, 100), random.Random(1).randbytes(32000))
            im.putpalette([v for v in range(256) for _ in range(3)])
            im.save(work / "input.gif", interlace=False)
            data = (work / "input.gif").read_bytes()
        (work / "input.gif").write_bytes(data)
        source = (APP / "a2img.c").read_text().split("static uint8_t prompt_url")[0]
        source = source.replace("#include <apple2.h>", "").replace(
            "#include <conio.h>", "#define clrscr()\n#define cputs(x)\n"
            "static volatile unsigned char key;\n#define kbhit() key\n#define cgetc()")
        (work / "test.c").write_text(source + HARNESS)
        subprocess.run(["cl65", "-t", "sim6502", "-Oirs", "-I", str(APP),
                        "-o", "test", "test.c"], cwd=work, check=True)
        subprocess.run(["sim65", "test"], cwd=work, check=True)
        expected = Image.open(work / "input.gif").tobytes()
        for name in ("pixels.bin", "other.bin"):
            assert (work / name).read_bytes() == expected, name
        print("Both decodes match all 32,000 pixel indices.")


if __name__ == "__main__":
    test_resume(sys.argv[1] if len(sys.argv) > 1 else None)
