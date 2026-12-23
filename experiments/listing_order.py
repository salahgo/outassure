"""Is the casco host/container difference caused by directory order? Same inputs, same container, different temporary directories."""
import json
from pathlib import Path

from kit import RES, sandbox
from run import Exp

x = Exp("casco", 1)
C = x.C
st = C.state("ref").spec.task("avg10")
inputs = {n: x.execute("ref", n)["raw"] for n in st.needs}
orig, res = sandbox.container, {}
for name, tmp in (("tmpfs", "/tmp"), ("tmpfs again", "/tmp"), ("ext4 a", "/tk/out/a"), ("ext4 b", "/tk/out/b"), ("ext4 c", "/tk/out/c")):
    out = C.work / "order" / name.replace(" ", "_")
    (out / Path(tmp).name).mkdir(parents=True, exist_ok=True)
    sandbox.container = lambda m, n, e, *a, **k: orig(m, n, {**e, "TMPDIR": tmp}, *a, **k)
    r = C.run_task("ref", "avg10", 0, C.state_tree("ref", None, "full"), C.env_root, {}, inputs, out, trace=False)
    res[name] = {k: r["outputs"].get(k) for k in ("maae_DKF_GP_t9", "maae_DKF_GP_avg", "nrmse_NN_t1")}
    print(name, r["status"], res[name])
(RES / "listing_order.json").write_text(json.dumps(res, indent=1))
