"""Opt-in live checks with local Ollama and temporary service databases."""
from live_demo import fixture
from memory import Memory
from thought_sdk import Client
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess,sys,os,secrets,socket


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        g=fixture()
        Memory(tuple(g.nodes.values()),(g.edges["cooldown"][0][2],)).save(path/"base.json")
        subprocess.run([sys.executable,"-B","wave_cross.py",path/"base.json",path/"index.json","--database",path/"index.db"],check=True)
        for mode in ("adaptive","energy","energy-parallel","controlled","cross"):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1",0))
                os.environ["THOUGHT_PORT"]=str(sock.getsockname()[1])
            os.environ["THOUGHT_TOKEN"]=secrets.token_urlsafe(32)
            cmd=[sys.executable,"-B","thought_service.py"]
            subprocess.run(cmd+["--database",path/(mode+".db"),"--snapshot",path/"base.json","--background","--allow-atlas","--wave",mode]+(["--wave-index",path/"index.json"] if mode=="cross" else []),check=True)
            try:
                c=Client()
                assert c.capabilities()["wave"]==mode
                assert len(c.atlas()["nodes"])==2
                r=c.wait(c.start("cooldown")["id"])
                print(mode,r)
                assert r["status"] in ("accepted","abstained")
            finally:
                subprocess.run(cmd+["--stop"],check=True)
