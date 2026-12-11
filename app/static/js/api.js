/* Thin fetch wrapper around the REST API. Business rules stay on the server. */
window.WiremitApi = (function () {
  async function request(method, path, body) {
    const options = { method, headers: { Accept: "application/json" } };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    let response;
    try {
      response = await fetch(path, options);
    } catch (networkError) {
      throw new Error("Could not reach the server. Check your connection and try again.");
    }
    let data = null;
    try { data = await response.json(); } catch (_) { /* empty or non-JSON body */ }
    if (!response.ok) {
      throw new Error((data && data.detail) || "Request failed (" + response.status + ").");
    }
    return data;
  }
  return {
    feePreview: (amount) => request("GET", "/fee-preview?amount=" + encodeURIComponent(amount)),
    cancelTransfer: (id) => request("PATCH", "/transfers/" + id + "/cancel"),
  };
})();
