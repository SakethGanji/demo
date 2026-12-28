window.API_URL = "https://api.example.invalid/v2";
window.settings = { retries: 3, "timeout_ms": 5000, nested: { debug: false, hosts: ["a.example.invalid", "b.example.invalid"] }, token: "abc" + "def" };
var OTHER = {
  // comment
  base: location.origin + "/x", ok: true
};
