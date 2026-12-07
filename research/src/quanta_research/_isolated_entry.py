"""Trusted bootstrap run inside the private Linux namespaces."""

import ctypes
import errno
import json
import os
import resource
import sys


def restrict() -> None:
    """Set hard process limits and load the syscall restrictions."""
    for key, limit in (
        (resource.RLIMIT_AS, 192 * 1024 * 1024),
        (resource.RLIMIT_FSIZE, 8192),
        (resource.RLIMIT_CPU, 1),
        (resource.RLIMIT_NOFILE, 32),
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_MEMLOCK, 0),
    ):
        resource.setrlimit(key, (limit, limit))

    library = ctypes.CDLL("/usr/lib/libseccomp.so.2")
    library.seccomp_init.argtypes = [ctypes.c_uint32]
    library.seccomp_init.restype = ctypes.c_void_p
    library.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    library.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    library.seccomp_load.argtypes = [ctypes.c_void_p]
    library.seccomp_release.argtypes = [ctypes.c_void_p]
    context = library.seccomp_init(0x7FFF0000)  # SCMP_ACT_ALLOW
    if not context:
        raise RuntimeError("Could not initialize syscall rules.")
    try:
        for name in (
            b"socket", b"socketpair", b"clone", b"clone3", b"fork", b"vfork",
            b"execve", b"execveat", b"unshare", b"setns", b"io_uring_setup",
            b"keyctl", b"add_key", b"request_key", b"bpf",
        ):
            number = library.seccomp_syscall_resolve_name(name)
            deny = 0x00050000 | errno.EPERM  # SCMP_ACT_ERRNO
            if number < 0 or library.seccomp_rule_add(context, deny, number, 0) != 0:
                raise RuntimeError("Could not install syscall rule.")
        if library.seccomp_load(context) != 0:
            raise RuntimeError("Could not load syscall rules.")
    finally:
        library.seccomp_release(context)


def main() -> None:
    """Apply restrictions before handling an approved source and its data grant."""
    if sys.version_info[:3] != (3, 14, 10):
        raise RuntimeError("Unsupported isolated Python runtime.")
    restrict()
    os.environ.clear()
    request = json.load(sys.stdin)
    if request == {"op": "probe"}:
        value = True
    else:
        scope = {"__name__": "quanta_user_code"}
        exec(compile(request["source"], "<approved Python>", "exec"), scope)
        if request["op"] == "evaluate":
            value = scope["evaluate"](request["grant"]["inputs"], request["grant"]["parameters"])
        else:
            value = scope["on_close"](request["grant"])
    print(json.dumps({"value": value}, allow_nan=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
