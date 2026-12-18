import importlib.machinery, importlib.util, os, pty, signal, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("promptsafe", os.path.join(HERE, "promptsafe"))
spec = importlib.util.spec_from_loader("promptsafe", loader)
ps = importlib.util.module_from_spec(spec)
loader.exec_module(ps)

# replay logic
assert ps.segments("hello\r") == [("sent", "hello")]
assert ps.segments("helo\x7f\x7fllo wrld\x1b[D\x1b[D\x1b[Do") == [("unsent", "hello world")]
assert ps.segments("line one\\\rline two") == [("unsent", "line one\nline two")]
assert ps.segments("a\x1b\rb") == [("unsent", "a\nb")]
assert ps.segments("x \x1b[200~pasted\rtext\x1b[201~ y") == [("unsent", "x pasted\ntext y")]
assert ps.segments("oops\x03keep going") == [("cleared", "oops"), ("unsent", "keep going")]
assert ps.segments("one two\x17three") == [("unsent", "one three")]
assert ps.segments("salom dunyo, привет") == [("unsent", "salom dunyo, привет")]
assert ps.segments("1\r\x1b[B\r") == [("sent", "1")]  # menu picks and arrows add nothing

# end to end: run the real wrapper in a pty, type, then kill it like a power cut
with tempfile.TemporaryDirectory() as home:
    env = dict(os.environ, HOME=home)
    pid, fd = pty.fork()
    if pid == 0:
        os.execvpe(sys.executable, [sys.executable, os.path.join(HERE, "promptsafe"), "run", "cat"], env)
    time.sleep(0.5)
    os.write(fd, b"first prompt\r")
    os.write(fd, "my long unsent prompt, uzbekcha: o\u2018zbek".encode())
    time.sleep(1.5)  # let the once-a-second full sync happen
    os.kill(pid, signal.SIGKILL)
    os.waitpid(pid, 0)
    out = subprocess.run([sys.executable, os.path.join(HERE, "promptsafe"), "-l"],
                         env=env, capture_output=True, text=True).stdout
    assert "my long unsent prompt" in out and "first prompt" not in out, out

print("ok")
