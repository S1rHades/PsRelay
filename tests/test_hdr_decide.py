"""HDR output's decision (hdr_decide, hdr_assume_pq), compiled on its own from
the engine source (plain C between the HDR_DECIDE markers)."""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

MAIN = r"""
static int fail(const char *what) { printf("WRONG: %s\n", what); return 1; }

int main(void)
{
  HdrPlan p;
  /* HDR stream, Auto, Windows HDR on, a 600-nit monitor: HDR10 out, tone
     mapped to 600 nits, black level passed on. */
  p = hdr_decide(true, true, true, 600.0f, 0.05f);
  if(!p.hdr || p.max_nits != 600.0f || p.min_nits != 0.05f) return fail("HDR screen gets HDR10 at its peak");
  /* Windows HDR off on that screen: SDR swapchain (tone mapped). */
  p = hdr_decide(true, true, false, 600.0f, 0.05f);
  if(p.hdr) return fail("Windows HDR off: SDR");
  /* The setting Off: SDR even on an HDR screen. */
  p = hdr_decide(false, true, true, 600.0f, 0.05f);
  if(p.hdr) return fail("HDR output Off: SDR");
  /* An SDR stream is never sent as HDR. */
  p = hdr_decide(true, false, true, 600.0f, 0.05f);
  if(p.hdr) return fail("SDR stream stays SDR");
  /* No peak reported, or an unbelievable one: a typical 1000-nit HDR TV. */
  p = hdr_decide(true, true, true, 0.0f, 0.0f);
  if(!p.hdr || p.max_nits != 1000.0f || p.min_nits != 0.0f) return fail("unknown peak: 1000 nits");
  p = hdr_decide(true, true, true, 80.0f, 0.0f);
  if(p.max_nits != 1000.0f) return fail("80 nits isn't an HDR peak");
  p = hdr_decide(true, true, true, 1499.0f, 9.0f);
  if(p.max_nits != 1499.0f || p.min_nits != 0.0f) return fail("bright screen kept, odd black level dropped");

  /* Untagged 10-bit picture while HDR was asked of the PS5: taken as HDR10. */
  if(!hdr_assume_pq(true, false, true, 10)) return fail("untagged 10-bit HDR stream");
  /* Tagged already, 8-bit, SDR asked, or tagged as something else: no. */
  if(hdr_assume_pq(true, true, false, 10)) return fail("tagged: nothing to assume");
  if(hdr_assume_pq(true, false, true, 8)) return fail("8-bit isn't HDR10");
  if(hdr_assume_pq(false, false, true, 10)) return fail("SDR asked");
  if(hdr_assume_pq(true, false, false, 10)) return fail("tagged SDR transfer is believed");
  printf("OK\n");
  return 0;
}
"""


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs gcc")
def test_hdr10_only_for_hdr_streams_on_hdr_screens_with_auto(tmp_path):
    src = (ROOT / "engine" / "psrelay_engine.c").read_text(encoding="utf-8")
    part = re.search(r"// HDR_DECIDE_BEGIN.*?// HDR_DECIDE_END", src, re.S).group(0)
    c = tmp_path / "t.c"
    c.write_text("#include <stdio.h>\n#include <stdbool.h>\n" + part + "\n" + MAIN, encoding="utf-8")
    exe = tmp_path / "t"
    subprocess.run(["gcc", "-O2", "-Wall", "-Werror", "-Wno-unused-function", "-o", str(exe), str(c), "-lm"], check=True)
    out = subprocess.run([str(exe)], capture_output=True, text=True)
    assert out.returncode == 0 and "OK" in out.stdout, out.stdout
