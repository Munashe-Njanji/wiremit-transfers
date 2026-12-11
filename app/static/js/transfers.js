/* Create-transfer page: recipient filtering and a fee preview fetched from the server. */
document.addEventListener("DOMContentLoaded", function () {
  var customer = document.getElementById("customer_id");
  var recipient = document.getElementById("recipient_id");
  var amount = document.getElementById("amount");
  var msg = document.getElementById("preview-msg");
  var fields = {
    amount: document.querySelector("[data-preview=amount]"),
    fee: document.querySelector("[data-preview=fee]"),
    total: document.querySelector("[data-preview=total]"),
  };

  function filterRecipients() {
    Array.prototype.forEach.call(recipient.options, function (opt) {
      if (!opt.value) { return; }
      var match = !customer.value || opt.getAttribute("data-customer") === customer.value;
      opt.hidden = !match;
      opt.disabled = !match;
      if (!match && opt.selected) { recipient.value = ""; }
    });
  }

  function clearPreview(text) {
    Object.keys(fields).forEach(function (k) { fields[k].textContent = "-"; });
    msg.textContent = text;
  }

  var timer = null;
  function updatePreview() {
    clearTimeout(timer);
    var value = amount.value.trim();
    if (!value) { amount.removeAttribute("aria-invalid"); clearPreview("Preview only. The server calculates the final fee."); return; }
    timer = setTimeout(function () {
      WiremitApi.feePreview(value).then(function (r) {
        amount.removeAttribute("aria-invalid");
        fields.amount.textContent = "USD " + r.amount;
        fields.fee.textContent = "USD " + r.fee;
        fields.total.textContent = "USD " + r.total;
        msg.textContent = "Preview only. The server calculates the final fee.";
      }).catch(function (e) {
        amount.setAttribute("aria-invalid", "true");
        clearPreview(e.message);
      });
    }, 250);
  }

  customer.addEventListener("change", filterRecipients);
  amount.addEventListener("input", updatePreview);
  filterRecipients();
  if (amount.value) { updatePreview(); }
});
