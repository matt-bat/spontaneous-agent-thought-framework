import { ThoughtClient } from "./thought_sdk.mjs";
import assert from "node:assert/strict";
import { setTimeout as sleep } from "node:timers/promises";

const client = new ThoughtClient();
assert.equal((await client.capabilities()).version, "1.0");
await client.activity();
const job = await client.start("cooldown", "test-synthetic-node");
assert.equal((await client.start("cooldown", "test-synthetic-node")).id, job.id);
let receipt;
for (let i = 0; i < 500; i++) {
  receipt = await client.status(job.id);
  if (!["queued","running"].includes(receipt.status)) break;
  await sleep(200);
}
assert.equal(receipt.status, "accepted", JSON.stringify(receipt));
const items = await client.thoughts();
assert(items.some(x => x.id === receipt.proposal));
await client.feedback(receipt.proposal, "useful");
assert.equal((await client.thoughts()).find(x => x.id === receipt.proposal).rating, "useful");
console.log("Node SDK verified", receipt);
