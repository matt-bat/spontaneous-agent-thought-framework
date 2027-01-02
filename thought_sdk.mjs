/** Node 22+ local client. No credentials are sent through redirects. */
import { randomUUID } from "node:crypto";

export class ThoughtClient {
  #token;
  #base;
  constructor({ token = process.env.THOUGHT_TOKEN, port = process.env.THOUGHT_PORT || 8176 } = {}) {
    if (!token || !/^\d{1,5}$/.test(String(port)) || +port < 1 || +port > 65535)
      throw new Error("Invalid thought service configuration");
    this.#token = token;
    this.#base = "http://127.0.0.1:" + Number(port) + "/v1/";
  }
  async #send(path, data) {
    const response = await fetch(this.#base + path, {
      method: data === undefined ? "GET" : "POST",
      headers: { authorization: "Bearer " + this.#token, "content-type": "application/json" },
      body: JSON.stringify(data), redirect: "error", signal: AbortSignal.timeout(5000)
    });
    const value = await response.json();
    if (!response.ok) throw Object.assign(new Error(value.error), { status: response.status });
    return value;
  }
  #id(value) {
    if (!/^[a-f0-9]{32}$/.test(value)) throw new Error("Invalid ID");
    return value;
  }
  async capabilities() {
    const result = await this.#send("capabilities");
    if (!result.version.startsWith("1.")) throw new Error("Incompatible service");
    return result;
  }
  start(focus = null, key = randomUUID()) { return this.#send("runs", {focus, key}); }
  status(id) { return this.#send("runs/" + this.#id(id)); }
  cancel(id) { return this.#send("runs/" + this.#id(id) + "/cancel", {}); }
  atlas() { return this.#send("atlas"); }
  async thoughts() { return (await this.#send("thoughts")).items; }
  async mechanisms() { return (await this.#send("mechanisms")).items; }
  approveMechanism(id,triggers,principle) { return this.#send("mechanisms/"+this.#id(id)+"/approve",{triggers,principle}); }
  revokeMechanism(id) { return this.#send("mechanisms/"+this.#id(id)+"/revoke",{}); }
  feedback(id, rating) { return this.#send("thoughts/" + this.#id(id) + "/feedback", {rating}); }
  activity() { return this.#send("activity", {}); }
  observe(key, text, related, source) { return this.#send("observations", {key, text, related, source}); }
  forget(id) { return this.#send("forget", {id}); }
  paused(paused) { return this.#send("pause", {paused}); }
}
