"""Takeover packages: parser, shadows, planning, inheritance (D140)."""
import itertools
import math
import os
import random
import sys
from pathlib import Path

import pytest

from outassure import inherit, package, plan, sandbox
from outassure.record import parse


def test_parser_covers_relative_unfinished_denied_and_children():
    tr = parse([
        '10 openat(AT_FDCWD</w>, "a.txt", O_RDONLY|O_CLOEXEC) = 3</w/a.txt>\n',
        '10 openat(AT_FDCWD</w>, "d", O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY) = 4</w/d>\n',
        '11 openat(AT_FDCWD</w>, "b.txt", O_RDONLY <unfinished ...>\n',
        '10 newfstatat(AT_FDCWD</w>, "../x", 0x7f, 0) = 0\n',
        '11 <... openat resumed>)           = -1 EACCES (Permission denied)\n',
        '10 access("/w/no", F_OK) = -1 ENOENT (No such file or directory)\n',
        '10 openat(AT_FDCWD</w>, "out", O_WRONLY|O_CREAT|O_TRUNC, 0666) = 5</w/out>\n',
        '10 openat(AT_FDCWD</w>, "out", O_RDONLY) = 6</w/out>\n',
        '10 execve("/bin/cat", ["cat", "z"], 0x0 /* 3 vars */) = 0\n',
        '10 openat(AT_FDCWD</w>, "caf\\303\\251", O_RDONLY) = 7</w/caf\\303\\251>\n',
        '10 connect(3<socket:[1]>, {sa_family=AF_INET, sin_port=htons(80), sin_addr=inet_addr("1.2.3.4")}, 16) = 0\n',
        '10 access("rel", R_OK) = -1 EACCES (Permission denied)\n'], "/w")
    assert tr.reads == {"/w/a.txt", "/bin/cat", "/w/café"}
    assert tr.dirs == {"/w/d"} and tr.denied == {"/w/b.txt", "/w/rel"} and tr.absent == {"/w/no"}
    assert "/x" in tr.stats and tr.writes == {"/w/out"} and tr.network
    assert tr.unresolved in (0, 1)


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permission bits")
def test_shadow_keeps_metadata_and_refuses_content(tmp_path):
    s = tmp_path / "s"
    (s / "d").mkdir(parents=True)
    (s / "d/a").write_text("hello")
    (s / "d/b").write_text("secret!")
    (s / "l").symlink_to("d/a")
    os.utime(s / "d", (946684800, 946684800))
    package.build(s, tmp_path / "sh", {"d/a"}, "shadow", link=False)
    package.build(s, tmp_path / "ba", {"d/a"}, "bare", link=False)
    a, b = os.stat(s / "d/b"), os.stat(tmp_path / "sh/d/b")
    assert (a.st_size, a.st_mtime_ns) == (b.st_size, b.st_mtime_ns) and b.st_blocks == 0
    assert sorted(os.listdir(tmp_path / "sh/d")) == ["a", "b"] and os.listdir(tmp_path / "ba/d") == ["a"]
    assert os.stat(s / "d").st_mtime_ns == os.stat(tmp_path / "sh/d").st_mtime_ns == os.stat(tmp_path / "ba/d").st_mtime_ns and os.stat(s).st_mtime_ns == os.stat(tmp_path / "sh").st_mtime_ns
    with pytest.raises(PermissionError):
        open(tmp_path / "sh/d/b")
    assert (tmp_path / "sh/l").read_text() == "hello"
    m = package.manifest(s, {"d/a"})
    assert m["d/b"]["sha256"] == package.digest(s / "d/b") and not m["d/b"]["content"]


def _random_workflow(rng):
    n = rng.randrange(2, 7)
    needs = {t: [p for p in range(t) if rng.random() < 0.45] for t in range(n)}
    files = [f"f{i}" for i in range(6)]
    reads = {t: rng.sample(files, rng.randrange(1, 4)) for t in range(n)}
    size = {f: math.inf if rng.random() < 0.1 else rng.randrange(1, 30) for f in files}
    out = {t: rng.randrange(1, 30) for t in range(n)}
    return needs, reads, size, out, rng.sample(files, rng.randrange(1, 3)), rng.sample(range(n), 1)


def test_minimum_cut_equals_exhaustive_search():
    rng = random.Random(7)
    inf = 0
    for _ in range(400):
        needs, reads, size, out, ed, cl = _random_workflow(rng)
        forced = plan.affected(needs, reads, ed, cl)
        anc = plan.ancestors(needs, forced) - forced
        best = min(plan.evaluate(needs, reads, size, out, forced | set(x))[0]
                   for k in range(len(anc) + 1) for x in itertools.combinations(sorted(anc), k))
        p = plan.optimal(needs, reads, size, out, ed, cl)
        assert p.cost == best
        inf += math.isinf(best)
    assert inf  # unshippable inputs occur


def test_inheritance_reacts_to_content_names_listings_and_absence():
    f = lambda d: {"sha256": d, "size": 1, "mtime_ns": 0, "content": True}  # noqa: E731
    old = {"d": {"dir": True}, "d/a": f("1"), "d/b": f("2"), "x": f("3")}
    tr = {"reads": {"d/a"}, "dirs": {"d"}, "absent": {"opt.py"}, "stats": {"x"}}
    assert inherit.changed_reads(tr, old, old) == []
    assert inherit.changed_reads(tr, old, {**old, "d/a": f("9")}) == ["d/a"]
    assert inherit.changed_reads(tr, old, {**old, "d/b": f("9")}) == []      # listed by name only
    assert inherit.changed_reads(tr, old, {**old, "d/c": f("9")}) == ["d"]
    assert inherit.changed_reads(tr, old, {**old, "opt.py": f("9")}) == ["opt.py"]
    r = inherit.decide(["a", "b", "c"], {"b": ["a"], "c": ["b"]}, {k: tr for k in "abc"}, old, old,
                       lambda *_: pytest.fail("nothing to rerun"))
    assert {v[0] for v in r.values()} == {"inherited"}
    r = inherit.decide(["a", "b"], {"b": ["a"]}, {"b": tr}, old, old, lambda t, i: (None, ["f"], False))
    assert r["a"][0] == "flagged" and r["b"][0] == "blocked"


def test_links_are_resolved_to_the_files_behind_them():
    tr = parse(['1 symlink("/tk/state/up/data", "/tmp/t/data") = 0\n', '1 symlinkat("data/x", 5</tmp/t>, "y") = 0\n',
                '1 openat(AT_FDCWD</tmp/t>, "y/v.csv", O_RDONLY) = -1 EACCES (Permission denied)\n'], "/tk/state")
    assert tr.refusals == ["/tmp/t/y/v.csv"] and tr.original(tr.refusals[0]) == "/tk/state/up/data/x/v.csv"


def test_refusal_through_an_alias_is_flagged():
    """D140 A5: the program linked a package directory into /tmp and read a shadow through the link."""
    tr = parse(['1 openat(AT_FDCWD</tmp/t>, "data/v.csv", O_RDONLY|O_CLOEXEC) = -1 EACCES (Permission denied)\n',
                '1 openat(AT_FDCWD</tmp/t>, "/dev/nvidia-uvm", O_RDWR) = -1 EACCES (Permission denied)\n'], "/tk/state")
    assert sandbox.flagged(tr) == ["/tmp/t/data/v.csv"]


def test_directories_of_the_base_image_are_matched_as_directories():
    """D153: the prefix "/lib" also matched "/library", so refusals of a project mounted there were ignored."""
    for p, n in (("/library/data.csv", 1), ("/libdata/x", 1), ("/lib/x86_64-linux-gnu/libc.so.6", 0), ("/lib64/ld-linux-x86-64.so.2", 0), ("/usr/lib/R/x", 0)):
        tr = parse(['1 write(1<pipe:[7]>, "ab", 2) = 2\n', f'1 openat(AT_FDCWD</w>, "{p}", O_RDONLY) = -1 EACCES (Permission denied)\n', '1 write(1<pipe:[7]>, "cd", 2) = 2\n'], "/w")
        assert len(sandbox.flagged(tr)) == n and tr.certified == (2 if n else 4), p


def test_certified_prefix_counts_only_writes_finished_before_the_first_refusal():
    head = '1 write(1<pipe:[7]>, "ab", 2) = 2\n'
    lines = [head, '1 write(2<pipe:[8]>, "err", 3) = 3\n', '2 openat(AT_FDCWD</w>, "x", O_RDONLY <unfinished ...>\n',
             '1 write(1<pipe:[7]>, "cd", 2) = 2\n', '2 <... openat resumed>) = -1 EACCES (Permission denied)\n', '1 write(1<pipe:[7]>, "ef", 2) = 2\n']
    assert parse(lines, "/w").certified == 2           # the refused call had begun before "cd" was written
    assert parse([head, lines[3]], "/w").certified == 4
    assert parse(['1 openat(AT_FDCWD</w>, "/usr/x", O_RDONLY) = -1 EACCES (x)\n', head], "/w").certified == 2


def test_certified_prefix_ignores_the_pipelines_of_helper_processes():
    lines = ['1 execve("/usr/bin/R", ["R"], 0x0 /* 3 vars */) = 0\n', '2 write(1<pipe:[9]>, "x86\\n", 4) = 4\n', '1 write(1<pipe:[7]>, "ab", 2) = 2\n', '3 write(1<pipe:[7]>, "child", 5) = 5\n']
    assert parse(lines, "/w").certified == 7


def _steps(*lines):
    from outassure import islands
    t = ""
    for i, (names, extra) in enumerate(lines, 1):
        t += f"step\t{i}\n" + "".join(f"names\t{n}\n" for n in names.split()) + "".join(f"{e.replace('=', chr(9), 1)}\n" for e in extra) + "end\n"
    s = islands.read_steps(t)
    s[1].refused = True
    return s


def test_islands_follow_variables_methods_exports_and_hidden_state():
    from outassure import islands
    meta = {"P": {"exports": {"foo"}, "methods": {("print", "pcl"), ("mygen", "lm")}, "attaches": set(), "needs": set()}}
    s = _steps(("x", ["assigned=x", "clean=x"]), ("library P y <- z", ["assigned=y", "byref=e"]), ("x print", []), ("y", []), ("foo", []), ("e", []), ("x", ["classes=pcl"]),
               ("x", ["classes=lm"]), ("x mygen", ["classes=lm"]), ("rnorm", ["rng=1"]), ("set.seed", ["rng=1", "clean=.Random.seed"]), ("lines x", []), ("get", ["reflective=1"]), ("y", ["clean=y"]), ("x", []))
    ok = islands.certify(s, {"P"}, meta, {"print"}, {"lines"})
    #              x   lib  use  y      foo    env    print.pcl  lm   mygen.lm rng    set.seed overwrites it, graphics reflective
    assert ok == [True, False, True, False, False, False, False, True, False, False, True, False, False, False, True]
    assert not any(islands.certify(_steps(("a", []), ("options", ["wide=options", "names=options"]), ("b", [])), set(), {}, set())[1:])
    s = _steps(("a", []), ("library P", []), ("b", []))
    assert islands.certify(s, {"P"}, {"P": {**meta["P"], "exports": None}}, set()) == [True, False, False]


def test_absent_methods_for_generics_of_shipped_packages_and_packages_attached_by_code():
    """D143 A2: broom's tidy() methods used inside crossmap; tidyverse attaching dplyr."""
    from outassure import islands
    e = {"methods": set(), "attaches": set(), "needs": set()}
    meta = {"broom": {**e, "exports": {"tidy"}, "methods": {("tidy", "lm")}, "needs": {"generics"}}, "generics": {**e, "exports": {"tidy"}},
            "crossmap": {**e, "exports": {"cross_fit"}, "needs": {"generics"}}, "other": {**e, "exports": {"h"}},
            "tidyverse": {**e, "exports": set(), "needs": {"dplyr"}}, "dplyr": {**e, "exports": {"filter"}}}
    s = _steps(("a", []), ("requireNamespace broom", []), ("cross_fit", []), ("h", []), ("filter", []))
    assert islands.certify(s, {"broom"}, meta, set()) == [True, False, False, True, True]
    s = _steps(("a", []), ("library crossmap", []), ("cross_fit", []), ("h", []))   # refused while a shipped package was attached
    assert islands.certify(s, {"broom"}, meta, set()) == [True, False, False, True]
    s = _steps(("a", []), ("library tidyverse", []), ("filter", []), ("h", []))
    assert islands.certify(s, {"tidyverse"}, meta, set()) == [True, False, False, True]


def test_attempted_packages_are_read_off_the_trace():
    from outassure import islands
    s = _steps(("a", []), ("b", []))
    s[1].refused = False
    m = '1 newfstatat(AT_FDCWD</w>, "/tk/mark/%s", 0x7, 0) = -1 ENOENT\n'
    islands.locate([m % 1, m % 0, m % 2, '1 openat(AT_FDCWD</w>, "/tk/lib/broom/Meta/nsInfo.rds", O_RDONLY) = 3</tk/sh/broom/Meta/nsInfo.rds>\n', '1 openat(AT_FDCWD</w>, "/tk/lib/zoo/Meta/package.rds", O_RDONLY) = 3</x>\n',
                    '1 openat(AT_FDCWD</w>, "/tk/lib/tidyr/R/tidyr", O_RDONLY) = -1 EACCES (Permission denied)\n', m % 0], s, "/w")
    assert s[1].attempted == {"broom", "tidyr"} and s[1].refused and not s[0].attempted


def test_refusals_are_charged_to_the_step_between_markers():
    from outassure import islands
    s = _steps(("a", []), ("b", []), ("c", []))
    for x in s:
        x.refused = False
    early = islands.locate(['1 newfstatat(AT_FDCWD</w>, "/tk/mark/1", 0x7, 0) = -1 ENOENT\n', '1 openat(AT_FDCWD</w>, "f", O_RDONLY) = 3</w/f>\n', '2 openat(AT_FDCWD</w>, "/tk/lib/P/R/P", O_RDONLY <unfinished ...>\n',
                            '1 newfstatat(AT_FDCWD</w>, "/tk/mark/2", 0x7, 0) = -1 ENOENT\n', '2 <... openat resumed>) = -1 EACCES (Permission denied)\n'], s, "/w")
    assert not early and [x.refused for x in s] == [True, False, False] and s[0].reads_files
    assert islands.locate(['1 openat(AT_FDCWD</w>, "/tk/lib/P/R/P", O_RDONLY) = -1 EACCES (Permission denied)\n'], s, "/w")


def test_files_that_a_tainted_step_could_have_written_are_a_channel():
    """D143 A1: a certified step looked for a file in /tmp that an exposed step would have created."""
    from outassure import islands
    m = '1 newfstatat(AT_FDCWD</w>, "/tk/mark/%s", 0x7, 0) = -1 ENOENT\n'

    def reads(*calls):
        s = _steps(("a", []), ("b", []))
        islands.locate([m % 1, *calls, m % 0, m % 2, m % 0], s, "/w")
        return s[0].reads_files
    assert reads('1 newfstatat(AT_FDCWD</w>, "/tmp/RtmpAb/pkg", 0x7, 0) = -1 ENOENT\n') and reads('1 openat(AT_FDCWD</w>, "x.csv", O_RDONLY) = 3</w/x.csv>\n')
    tmp = '1 newfstatat(AT_FDCWD</w>, "/tmp/RtmpAb/file1a2b3c4d5e", 0x7, 0) = -1 ENOENT\n'
    assert not reads(tmp) and reads(tmp, tmp)          # choosing a fresh name is harmless, looking again is not
    assert not reads('1 newfstatat(AT_FDCWD</w>, "/w", 0x7, 0) = 0\n', '1 openat(AT_FDCWD</w>, "Rplots.pdf", O_WRONLY|O_CREAT) = 3</w/Rplots.pdf>\n')


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignores permission bits")
def test_boundary_permission_bits_differ_without_a_refusal(tmp_path):
    """D145: what placeholders do not reproduce.  The paper states this limit; if it is ever repaired, change the text too."""
    f, s = tmp_path / "f", tmp_path / "s"
    f.write_text("x")
    f.chmod(0o644)
    package.make_shadow(str(s), 1, f.stat().st_mtime_ns)
    assert f.stat().st_mode & 0o444 and not s.stat().st_mode & 0o444  # stat succeeds with another answer
    assert os.access(f, os.R_OK) and not os.access(s, os.R_OK)  # asking for access is refused
    tr = parse([f'1 newfstatat(AT_FDCWD</w>, "{s}", {{st_mode=S_IFREG|000, st_size=1, ...}}, 0) = 0\n'], "/w")
    assert not tr.denied  # and only the latter leaves a refusal in the trace


def _infos(*specs):
    from outassure.islands import StepInfo
    return [StepInfo(i + 1, **s) for i, s in enumerate(specs)]


def test_after_an_unbounded_effect_the_implementation_abstains_for_good():
    """D149: the taint recurrence of the paper can certify again after the taint was the whole store (Lean: `recovery`); the implementation cannot (Lean: `absorbing`)."""
    from outassure.islands import certify
    s = _infos({"names": {"assign"}, "wide": {"assign"}, "refused": True}, {"names": {"print"}, "clean": set(), "out": ["[1] 1"]}, {"names": {"y"}, "clean": {"y"}}, {"names": {"y"}})
    assert certify(s, set(), {}, set()) == [False] * 4

    def recurrence(r, R, A, W):  # Definition 2, literally
        T, ok = set(), []
        for i in range(len(r)):
            affected = r[i] or bool(R[i] & T)
            ok.append(not affected)
            T = T | W[i] if affected else T - A[i]
        return ok
    V = {"x", "y"}
    assert recurrence([1, 0, 0], [set(), set(), {"x"}], [set(), {"x"}, set()], [V] * 3) == [False, True, True]
    star = {"*"}
    assert recurrence([1, 0, 0], [star, star, {"x"} | star], [set(), {"x"}, set()], [V | star] * 3) == [False] * 3


def test_output_before_a_refusal_inside_one_step_counts_for_the_event_prefix_only():
    from outassure.islands import certify
    tr = parse(['1 write(1<pipe:[7]>, "token\\n", 6) = 6\n', '1 openat(AT_FDCWD</w>, "/tk/sh/P/R/P.rdb", O_RDONLY) = -1 EACCES (Permission denied)\n', '1 write(1<pipe:[7]>, "late\\n", 5) = 5\n'], "/w")
    assert tr.certified == 6  # the token precedes the refusal
    assert certify(_infos({"refused": True, "out": ["token", "late"]}), {"P"}, {"P": {"exports": set(), "methods": set(), "attaches": set(), "needs": set()}}, set()) == [False]


def test_an_affected_variable_is_not_recovered_by_overwriting_it():
    from outassure.islands import certify
    s = _infos({"names": {"x"}, "assigned": {"x"}, "refused": True}, {"names": {"<-", "x"}, "assigned": {"x"}, "clean": {"x"}}, {"names": {"print", "x"}})
    assert certify(s, set(), {}, set()) == [False] * 3


def test_partial_recovery_counts_unchanged_output_from_the_first_refusal_on():
    """Definitions of D154: step 2 is refused, step 3 changes, steps 4 and 6 are unchanged, step 5 prints in neither run; the rule certifies steps 4 and 7, and 7 is false."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
    import recovery as rv
    r = rv.classify({"package": "p", "topic": "t", "reference": [2, 0, 3, 4, 0, 1, 10], "monitored": [2, 0, 1, 4, 0, 1, 90], "refused": [2], "differs": [3, 7], "certified": "1001001"})
    r["rules"] = dict.fromkeys(rv.RULES, r["certified"])
    assert (r["first"], r["group"], r["open"]) == (1, "mixed", [3, 5])
    o = rv.recovery([r], rv.weights([r]))
    assert (o["with_opportunity"], o["opportunity_steps"], o["opportunity_points"], o["frozen"]["recovered_steps"], o["frozen"]["recovered_points"], o["frozen"]["false_scripts"]) == (1, 2, 25, 1, 20, 1)
    x = rv.received([r], "frozen")
    assert (x["lines"], x["certified"], x["false"]) == (98, 96, 90)
    assert rv.classify({**r, "differs": []})["group"] == "equal" and rv.classify({**r, "differs": [1, 3, 4, 6, 7]})["group"] == "all changed"


def test_replication_scripts_are_counted_per_article_and_scored_like_the_earlier_tests():
    """D155 on hand-made records: article a fails and alters, b alters without a message, c is unharmed, d is not eligible."""
    sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "experiments" / x) for x in ("articles", ".")]
    import summary155 as s
    d = lambda status, n=0, notice=(): {"status": status, "n_differ": None if status != "ok" else n, "notice": list(notice)}  # noqa: E731
    g = {"n_flags": 1, "certified_lines": 2, "certified_wrong": 0}
    rows = [{"article": "a", "script": "1", "used": True, "beyond": 3, "default": d("error"), "guarded": g}, {"article": "a", "script": "2", "used": True, "beyond": 1, "default": d("ok", 2, ["x"]), "guarded": g},
            {"article": "b", "script": "1", "used": True, "beyond": 1, "default": d("ok", 1), "guarded": g}, {"article": "c", "script": "1", "used": True, "beyond": 0, "default": d("ok")}, {"article": "d", "script": "1", "used": False}]
    p = s.prevalence(rows)
    assert (p["articles"], p["scripts"], p["requesting"]["articles"], p["fails"]["articles"], p["altered"]["articles"], p["no message"]["articles"], p["both"]) == (3, 4, 2, 1, 2, 1, 1)
    assert p["alarm"] == {"requesting": {"fails": 1, "altered": 2}, "others": {"same": 1}, "refusal in all requesting": True} and p["prefix"] == {"runs": 3, "nonempty": 3, "wrong": 0}
    # three steps: printed before the refusal, refused, certified afterwards although the output differs
    st = [{"article": "b", "script": "1", "judged": True, "early": False, "refused_steps": [2], "certified": "101", "strict": "100", "reference": [2, 0, 2], "monitored": [2, 0, 1], "differs": [3]}]
    s.R = Path("/nonexistent")
    t = s.test(rows, st)
    assert (t["scripts"], t["coverage"]["baseline"], t["coverage"]["coverage"], t["coverage"]["false_scripts"], t["strict"]["coverage"], t["strict"]["false_scripts"]) == (1, 50, 100, 1, 50, 0)
    assert t["origin"]["altered"] == {"scripts": 1, "gain": 50, "gained": 1, "false": 1} and t["received"]["false"] == 1 and t["conditional_steps"] == 1


def test_causes_of_altered_replication_output_are_found_by_removing_parts_of_it():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/articles"))
    import kinds155 as K
    full = ["x", " expr min lq mean median uq max neval cld", "  f() 1 2 3.5 4 5 6 10  a ", "  g() 1 2 3.5 4 5 6 10   b", "y"]
    less = ["x", " expr min lq mean median uq max neval", "  f() 2 3 4.5 5 6 7 10", "  g() 2 3 4.5 5 6 7 10", "y"]
    wide = ["x", " expr min lq mean median uq max", "  f() 1 2 3.5 4 5 6", "  g() 1 2 3.5 4 5 6", " neval cld", "   10  a ", "   10   b", "y"]
    assert K.tables(full) == K.tables(less) == K.tables(wide) == ["x", "y"]
    info = lambda q: ["R version", "", "other attached packages:", "[1] a_1", "", "loaded via a namespace (and not attached):", *q, "", "z"]  # noqa: E731
    a, b = info(["[1] b_1 c_1", "[3] d_1"]), info(["[1] b_1 d_1"])
    assert K.session(a) == K.session(b) == ["R version", "", "", "", "z"]
    assert K.differ([a, a, a], b) == ["length"] and K.differ([full, full], less) == [1, 2, 3] and K.differ([full, less], full) == [] and K.differ([full, wide], less) is None


def test_downloads_start_in_an_empty_work_directory_and_a_lost_one_stops_the_runs(tmp_path, monkeypatch):
    sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "experiments" / x) for x in ("cran", "jss")]
    import email.message
    import io

    import enrol
    import study
    h = email.message.Message()
    h["Content-Disposition"] = 'attachment; filename="a.R"'

    class Reply(io.BytesIO):
        headers = h
    monkeypatch.setattr(enrol, "W", tmp_path / "new")
    monkeypatch.setattr(enrol.time, "sleep", lambda s: None)
    monkeypatch.setattr(enrol.urllib.request, "urlopen", lambda *a, **k: Reply(b"x <- 1"))
    assert enrol.fetch("https://example.org/a", tmp_path / "new/cases/1/a") == "a.R" and (tmp_path / "new/cases/1/a").read_bytes() == b"x <- 1"
    monkeypatch.setattr(study, "W", tmp_path)
    study.complete_library()  # nothing recorded: older work directories
    (tmp_path / "lost.json").write_text('["pkgconfig"]')
    with pytest.raises(SystemExit, match="pkgconfig"):
        study.complete_library()
    (tmp_path / "lost.json").write_text("[]")
    study.complete_library()


def test_monitor_2_counts_unlocking_links_in_writable_system_directories_and_empty_traces():
    """D164: two ways to read a placeholder without a refusal, and a trace that says nothing."""
    w = '1 write(1<pipe:[7]>, "ab", 2) = 2\n'
    f = lambda *l: parse(list(l), "/w")  # noqa: E731
    for call in ('chmod("/w/a", 0644) = 0', 'fchmodat(AT_FDCWD</w>, "a", 0644) = 0', 'fchmodat2(AT_FDCWD</w>, "a", 0644, 0) = 0', 'fchmodat(AT_FDCWD</w>, "/proc/self/fd/3", 0644) = 0',
                 'lsetxattr("/w/a", "system.posix_acl_access", "x", 28, 0) = 0'):
        t = f(w, f"1 {call}\n", w)
        assert t.unlocked and sandbox.flagged(t) and t.certified == 2, call
    own = '1 openat(AT_FDCWD</w>, "n", O_WRONLY|O_CREAT|O_TRUNC, 0666) = 5</w/n>\n'
    assert not sandbox.flagged(f(own, '1 chmod("/w/n", 0755) = 0\n')) and not sandbox.flagged(f('1 mkdir("/w/d", 0777) = 0\n', '1 chmod("d", 0755) = 0\n'))
    assert not sandbox.flagged(f('1 chmod("/w/a", 0644) = -1 EROFS (Read-only file system)\n', w))       # read-only mounts: nothing was unlocked
    assert not sandbox.flagged(f(own, '1 rename("/w/n", "/w/m") = 0\n', '1 chmod("/w/m", 0755) = 0\n'))    # an own file under a new name
    assert sandbox.flagged(f(own, '1 rename("/w/a", "/w/n") = 0\n', '1 chmod("/w/n", 0755) = 0\n'))        # a placeholder under the name of an own file
    assert sandbox.flagged(f('1 linkat(AT_FDCWD</w>, "a", AT_FDCWD</w>, "b", 0) = 0\n', '1 chmod("/w/b", 0755) = 0\n'))
    for d, n in (("/dev/shm/s", 1), ("/var/tmp/s", 1), ("/dev/mqueue/s", 1), ("/var/lock/s", 1), ("/run/lock/s", 1), ("/dev/nvidia-uvm", 0), ("/var/lib/s", 0)):
        assert len(sandbox.flagged(f(w, f'1 openat(AT_FDCWD</w>, "{d}", O_RDONLY) = -1 EACCES (Permission denied)\n'))) == n, d
    assert sandbox.flagged(f()) == ["<empty trace>"] and not sandbox.flagged(f(w))
    with pytest.raises(ValueError):
        sandbox.container([("/x", "/usr/local/lib/R/site-library", "ro")], "n", {})


def test_failed_lookups_in_the_library_are_open_questions_in_their_order():
    """D166"""
    t = lambda *l: parse(list(l), "/w", "/lib/R")  # noqa: E731
    miss = lambda p: f'1 newfstatat(AT_FDCWD</w>, "{p}", 0x7f, 0) = -1 ENOENT (No such file or directory)\n'  # noqa: E731
    r = t(miss("/lib/R/b/DESCRIPTION"), miss("/lib/R/a"), miss("/lib/R/b/Meta"), miss("/lib/Rx/c"), miss("/w/lib/R/d"))
    assert r.asked == ["b", "a"] and not r.listed
    assert t('1 openat(AT_FDCWD</w>, "/lib/R", O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_DIRECTORY) = 3</lib/R>\n').listed
    assert not t('1 openat(AT_FDCWD</w>, "/lib/R/a", O_RDONLY|O_DIRECTORY) = 3</lib/R/a>\n').listed and parse([miss("/lib/R/b")], "/w").asked == []


def test_least_stable_installation_on_models():
    """D166: the procedure against exhaustive search over all installations, for random adaptive programs on five packages with requirements."""
    rnd = random.Random(166)
    for _ in range(300):
        P = range(5)
        req = {p: {q for q in range(p) if rnd.random() < .2} for p in P}

        def cl(s):
            s = set(s)
            while (n := set().union(*(req[p] for p in s), s)) != s:
                s = n
            return frozenset(s)

        def prog(d):
            return ("out", rnd.randrange(3)) if d == 0 or rnd.random() < .15 else (rnd.choice(P), prog(d - 1), prog(d - 1))
        g = prog(5)

        def run(s):  # (output, first open question)
            x, first = g, None
            while x[0] != "out":
                first = x[0] if first is None and x[0] not in s else first
                x = x[1] if x[0] in s else x[2]
            return x[1], first
        s = cl(set())
        while (q := run(s)[1]) is not None:
            s = cl(s | {q})
        every = {cl(c) for k in range(6) for c in itertools.combinations(P, k)}
        stable = [t for t in every if run(t)[1] is None]
        assert s in stable and all(s <= t for t in stable) and all(run(t)[0] == run(s)[0] for t in every if s <= t)


def test_stable_command_judges_traces(tmp_path):
    """Verdicts of the command `stable` from short traces: a name that no library holds is open wherever and under whatever path it was looked up (D168, D169)."""
    from outassure.stable import judge
    for d in ("l1/aa", "l2/bb", "other", "w"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "alias").symlink_to("l1")
    t, libs = str(tmp_path), [str(tmp_path / "l1"), str(tmp_path / "l2")]
    line = lambda p, r="-1 ENOENT (No such file or directory)": f'7 newfstatat(AT_FDCWD<{t}/w>, "{p if p.startswith("/proc") or p[:1] != "/" else t + p}", 0x1, 0) = {r}\n'  # noqa: E731
    have = {libs[0]: {"aa"}, libs[1]: {"bb"}}
    run = lambda *x: judge([*x, line("/w/x", "0")], f"{t}/w", libs, have)  # noqa: E731
    assert run()["verdict"] == "stable"
    assert run(line("/l1/oo/DESCRIPTION"))["verdict"] == "not stable"                                    # only the first library
    assert run(line("/l2/oo"), line("/l1/pp"))["asked"] == ["oo", "pp"]                                  # in the order of the lookups, not of the libraries
    assert run(line("/alias/oo"))["asked"] == run(line("../alias/oo"))["asked"] == ["oo"]                # another name of the library
    assert run(f'7 symlink("{t}/l1", "{t}/w/k") = 0\n', line("/w/k/oo"), '7 openat(AT_FDCWD</w>, "", O_RDONLY) = 3<pipe:[1]>\n')["asked"] == ["oo"]  # a link that the script makes and may remove
    assert run(line("/l1/bb/DESCRIPTION"), line("/l2/bb/DESCRIPTION", "0"))["verdict"] == "stable"       # found in the second
    assert run(line("/l1/bb/DESCRIPTION"))["verdict"] == "undecided"                                     # installed, but looked for elsewhere only
    assert run(line("/other/oo/DESCRIPTION"))["verdict"] == "undecided"                                  # not a library of the session
    assert run(line("/proc/self/cwd/oo"))["verdict"] == "undecided"
    assert run(line("/w/DESCRIPTION", "0"))["verdict"] == "stable"                                       # the project around the script
    for flags in ("O_RDONLY|O_DIRECTORY", "O_RDONLY|O_NONBLOCK"):                                        # tar opens directories without O_DIRECTORY
        assert run(f'7 openat(AT_FDCWD<{t}/w>, "{t}/alias", {flags}) = 3<{t}/l1>\n')["verdict"] == "undecided"
    assert judge([], f"{t}/w", libs, have)["verdict"] == "no trace"


def test_stable_command_replaced_places_and_damaged_packages(tmp_path):
    """A link that was used and then replaced leaves no certificate; a damaged directory is no package (D171)."""
    from outassure.stable import installed, judge
    for d in ("l1", "p/sub"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "p/current").write_text("")  # as after the run: a file has replaced the link
    t, libs = str(tmp_path), [str(tmp_path / "l1")]
    look = f'7 newfstatat(AT_FDCWD<{t}/p>, "current", 0x1, 0) = -1 ENOENT (No such file or directory)\n'
    move = f'7 rename("pending", "{t}/p/current") = 0\n'
    run = lambda *x: judge([f'7 newfstatat(AT_FDCWD<{t}/p>, "sub", 0x1, 0) = 0\n', *x], f"{t}/p", libs, {libs[0]: set()})["verdict"]  # noqa: E731
    assert run(look, move) == "undecided" and run(move) == "stable" and run(f'7 mount("x", "{t}/p", 0, 0, 0) = 0\n') == "undecided"
    probe = f'7 newfstatat(AT_FDCWD<{t}/p>, "{t}/l1/translations/DESCRIPTION", 0x1, 0) = -1 ENOENT (No such file or directory)\n'
    start = '7 execve("/usr/lib/R/bin/exec/R", ["R"], 0x1) = 0\n'
    assert run(start, probe) == "stable" and run(start, probe, probe) == "not stable" and run(probe) == "not stable"
    import gzip
    for n, text, rds in (("good", "Package: good\nVersion: 1.0\nBuilt: R 4.4\n", gzip.compress(b"X good")), ("empty", "", b""), ("source", "Package: source\nVersion: 1.0\n", gzip.compress(b"source")), ("other", "Package: good\nVersion: 1\nBuilt: R\n", gzip.compress(b"good"))):
        (tmp_path / "l1" / n / "Meta").mkdir(parents=True)
        (tmp_path / "l1" / n / "DESCRIPTION").write_text(text)
        (tmp_path / "l1" / n / "Meta/package.rds").write_bytes(rds)
    assert installed(libs) == {libs[0]: {"good"}}


def test_original_path_ends_for_relative_names():
    from outassure.record import Trace
    assert Trace(links={"/a": "/b"}).original("pipe:[1]") == "pipe:[1]" and Trace(links={"/a": "/b"}).original("/a/c") == "/b/c"
