import asyncio
import contextlib

LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = 8080
TARGET_HOST = "127.0.0.1"
TARGET_PORT = 18789

async def pipe(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except (BrokenPipeError, ConnectionError):
        # A peer can disconnect while the proxy is draining buffered data.
        pass
    finally:
        with contextlib.suppress(Exception):
            writer.write_eof()
        writer.close()
        with contextlib.suppress(Exception):
            await writer.wait_closed()

async def handle(client_reader, client_writer):
    peer = client_writer.get_extra_info("peername")
    try:
        upstream_reader, upstream_writer = await asyncio.open_connection(
            TARGET_HOST,
            TARGET_PORT,
        )
    except OSError as exc:
        print(f"failed to connect upstream for {peer}: {exc}", flush=True)
        client_writer.close()
        with contextlib.suppress(Exception):
            await client_writer.wait_closed()
        return

    await asyncio.gather(
        pipe(client_reader, upstream_writer),
        pipe(upstream_reader, client_writer),
        return_exceptions=True,
    )

async def main():
    server = await asyncio.start_server(
        handle,
        LISTEN_HOST,
        LISTEN_PORT,
        backlog=256,
    )
    print(
        f"proxying {LISTEN_HOST}:{LISTEN_PORT} to {TARGET_HOST}:{TARGET_PORT}",
        flush=True,
    )
    async with server:
        await server.serve_forever()

asyncio.run(main())
