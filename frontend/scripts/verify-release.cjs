const assert = require("node:assert/strict");
const { URL } = require("node:url");

function validateReleaseEnvironment(env) {
  const api = new URL(env.EXPO_PUBLIC_HEH_API_URL || "");
  assert.equal(api.protocol, "https:", "Internal/release API must use HTTPS");
  assert(
    !api.username && !api.password && !api.search && !api.hash,
    "API URL contains credentials/query/fragment",
  );
  assert(
    !/(?:^localhost$|^127\.|\.invalid$|\.example$|\.test$|^example\.(?:com|org|net)$)/.test(
      api.hostname,
    ),
    "Set the actual staging API, not a placeholder",
  );
  assert.notEqual(env.EXPO_PUBLIC_HEH_USE_MOCK, "1", "Mock search cannot ship");
  assert.notEqual(env.EXPO_PUBLIC_HEH_USE_MOCK_SPEECH, "1", "Mock speech cannot ship");
  // Provider replacement was deferred; RCs must remain guest-only until that acceptance is reopened.
  assert(
    !env.EXPO_PUBLIC_SUPABASE_URL && !env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
    "RC auth remains disabled pending provider selection",
  );
  return api.origin;
}

if (require.main === module) {
  if (process.argv.includes("--self-test")) {
    const valid = { EXPO_PUBLIC_HEH_API_URL: "https://api.heh.app" };
    assert.equal(validateReleaseEnvironment(valid), "https://api.heh.app");
    for (const env of [
      {},
      { EXPO_PUBLIC_HEH_API_URL: "http://api.heh.app" },
      { EXPO_PUBLIC_HEH_API_URL: "https://api.example.invalid" },
      { ...valid, EXPO_PUBLIC_HEH_USE_MOCK: "1" },
      { ...valid, EXPO_PUBLIC_HEH_USE_MOCK_SPEECH: "1" },
      { ...valid, EXPO_PUBLIC_SUPABASE_URL: "https://project.supabase.co" },
    ]) {
      assert.throws(() => validateReleaseEnvironment(env));
    }
    console.log("PASS: actual HTTPS API, no mock search/speech or deferred auth in RC");
  } else if (process.env.EAS_BUILD_PROFILE !== "development") {
    validateReleaseEnvironment(process.env);
    console.log("Release environment preflight passed");
  }
}

module.exports = { validateReleaseEnvironment };
