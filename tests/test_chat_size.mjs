// AI-assisted implementation; see ATTRIBUTION.md.
import test from "node:test";
import assert from "node:assert/strict";
import { fitChatSize } from "../web/chat-size.mjs";
test("chat resizing remains within the viewport", () => {
  assert.deepEqual(fitChatSize(1500, 1500, 1200, 900), {
    width: 1164,
    height: 864,
  });
  assert.deepEqual(fitChatSize(50, 50, 1200, 900), { width: 320, height: 460 });
  assert.deepEqual(fitChatSize(450, 700, 300, 400, 12, 12), {
    width: 276,
    height: 376,
  });
});
