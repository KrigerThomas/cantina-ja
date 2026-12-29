const $ = (id) => document.getElementById(id);
const HISTORY_KEY = "cantina-pedidos";

const STATUS = {
  awaiting_payment: "Aguardando pagamento",
  paid: "Pago, é só retirar",
  cancelled: "Cancelado",
  refunded: "Estornado",
};

let products = [];
let maxQuantity = 10;
let cart = new Map(); // id do produto -> quantidade
let orders = [];

const money = (cents) =>
  (cents / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

// Monta elementos com textContent, então nenhum texto digitado vira HTML.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch("/api" + path, {
      method: options.method || "GET",
      headers: options.body ? { "Content-Type": "application/json" } : {},
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw { message: "Sem conexão com o servidor. Tente de novo.", fields: {} };
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    throw {
      status: response.status,
      message: data?.error?.message || "Algo deu errado. Tente de novo.",
      fields: data?.error?.fields || {},
    };
  }
  return data;
}

function showAlert(message = "") {
  $("alert").textContent = message;
  $("alert").hidden = !message;
}

// Desabilita o botão durante a chamada, para um clique duplo não repetir a ação.
async function withButton(button, action) {
  showAlert();
  button.disabled = true;
  try {
    await action();
  } catch (error) {
    showAlert(error.message);
  } finally {
    button.disabled = false;
  }
}

/* Cardápio e carrinho */

function renderMenu() {
  const menu = $("menu");
  menu.replaceChildren();
  for (const category of new Set(products.map((p) => p.category))) {
    menu.append(el("h3", { textContent: category }));
    for (const product of products.filter((p) => p.category === category)) {
      const button = el("button", { type: "button", textContent: "Adicionar" });
      button.setAttribute("aria-label", `Adicionar ${product.name}`);
      button.onclick = () => {
        showForm();
        changeQuantity(product.id, 1);
      };
      menu.append(
        el(
          "div",
          { className: "product" },
          el(
            "div",
            {},
            el("strong", { textContent: product.name }),
            el("small", { textContent: product.description })
          ),
          el("span", { className: "price", textContent: money(product.price_cents) }),
          button
        )
      );
    }
  }
}

function changeQuantity(productId, delta) {
  const quantity = Math.min((cart.get(productId) || 0) + delta, maxQuantity);
  if (quantity > 0) cart.set(productId, quantity);
  else cart.delete(productId);
  $("items-error").textContent = "";
  renderCart();
}

function renderCart() {
  const list = $("cart");
  list.replaceChildren();
  let total = 0;
  for (const [id, quantity] of cart) {
    const product = products.find((p) => p.id === id);
    total += product.price_cents * quantity;

    const less = el("button", { type: "button", textContent: "−" });
    less.setAttribute("aria-label", `Tirar um ${product.name}`);
    less.onclick = () => changeQuantity(id, -1);
    const more = el("button", {
      type: "button",
      textContent: "+",
      disabled: quantity >= maxQuantity,
    });
    more.setAttribute("aria-label", `Mais um ${product.name}`);
    more.onclick = () => changeQuantity(id, 1);

    list.append(
      el(
        "li",
        {},
        el("span", { textContent: product.name }),
        el("div", { className: "stepper" }, less, el("span", { textContent: quantity }), more)
      )
    );
  }
  $("cart-empty").hidden = cart.size > 0;
  $("cart-total").textContent = money(total);
}

/* Envio do pedido */

function setFieldError(inputId, errorId, message = "") {
  $(errorId).textContent = message;
  $(inputId)?.setAttribute("aria-invalid", String(Boolean(message)));
}

function showFieldErrors(fields) {
  setFieldError("customer-name", "name-error", fields.customer_name);
  setFieldError("pickup-time", "time-error", fields.pickup_time);
  $("items-error").textContent = fields.items || "";
}

function validateForm() {
  const fields = {};
  if (cart.size === 0) fields.items = "Escolha pelo menos um item.";
  if ($("customer-name").value.trim().length < 2) {
    fields.customer_name = "Informe um nome com pelo menos 2 letras.";
  }
  if (!$("pickup-time").value) fields.pickup_time = "Escolha um horário.";
  showFieldErrors(fields);
  if (fields.customer_name) $("customer-name").focus();
  else if (fields.pickup_time) $("pickup-time").focus();
  return Object.keys(fields).length === 0;
}

async function submitOrder() {
  let order;
  try {
    order = await request("/orders", {
      method: "POST",
      body: {
        customer_name: $("customer-name").value.trim(),
        pickup_time: $("pickup-time").value,
        items: [...cart].map(([product_id, quantity]) => ({ product_id, quantity })),
      },
    });
  } catch (error) {
    showFieldErrors(error.fields);
    throw error;
  }

  // Salva o pedido antes de pagar. Se o gateway falhar, dá para tentar de novo.
  cart = new Map();
  renderCart();
  saveOrder(order);
  showOrder(order);
  await createPayment(order);
}

/* Pedido e pagamento */

async function createPayment(order) {
  await request(`/orders/${order.id}/payment`, { method: "POST" });
  updateOrder(await request(`/orders/${order.id}`));
}

async function changePayment(order, action) {
  updateOrder(await request(`/orders/${order.id}/payment/${action}`, { method: "POST" }));
}

function updateOrder(order) {
  saveOrder(order);
  showOrder(order);
}

function showForm() {
  $("order-form").hidden = false;
  $("order-view").hidden = true;
  $("ticket-title").textContent = "Seu pedido";
  showAlert();
}

function showOrder(order) {
  $("order-form").hidden = true;
  $("order-view").hidden = false;
  $("ticket-title").textContent = `Pedido ${order.id.slice(0, 8)}`;
  $("order-status").textContent = STATUS[order.status];
  $("order-info").textContent = `${order.customer_name}, retirada às ${order.pickup_time}`;
  $("order-total").textContent = money(order.total_cents);
  $("order-items").replaceChildren(
    ...order.items.map((item) =>
      el(
        "li",
        {},
        el("span", { textContent: `${item.quantity} × ${item.product_name}` }),
        el("span", { textContent: money(item.quantity * item.unit_price_cents) })
      )
    )
  );

  const pending = order.payment?.status === "pending";
  $("pix").hidden = !pending;
  $("pix-code").value = pending ? order.payment.pix_code || "" : "";

  const actions = [];
  const addAction = (label, run, primary = false) => {
    const button = el("button", {
      type: "button",
      textContent: label,
      className: primary ? "primary" : "",
    });
    button.onclick = () => withButton(button, run);
    actions.push(button);
  };
  if (pending) {
    addAction("Simular pagamento", () => changePayment(order, "approve"), true);
    addAction("Cancelar pedido", () => changePayment(order, "cancel"));
  } else if (order.status === "awaiting_payment") {
    addAction("Gerar Pix", () => createPayment(order), true);
  } else if (order.status === "paid") {
    addAction("Pedir estorno", () => changePayment(order, "refund"));
  }
  addAction("Fazer novo pedido", async () => showForm());
  $("actions").replaceChildren(...actions);
  $("ticket-title").focus();
}

/* Histórico: o navegador guarda só os ids, os dados vêm sempre da API */

function readHistory() {
  try {
    const ids = JSON.parse(localStorage.getItem(HISTORY_KEY));
    return Array.isArray(ids) ? ids : [];
  } catch {
    return [];
  }
}

function saveOrder(order) {
  const index = orders.findIndex((o) => o.id === order.id);
  if (index >= 0) orders[index] = order;
  else orders.unshift(order);

  const ids = readHistory();
  if (!ids.includes(order.id)) {
    localStorage.setItem(HISTORY_KEY, JSON.stringify([order.id, ...ids].slice(0, 20)));
  }
  renderHistory();
}

function renderHistory() {
  const filter = $("filter").value;
  const visible = orders.filter((order) => !filter || order.status === filter);
  $("history").replaceChildren(
    ...visible.map((order) => {
      const date = new Date(order.created_at).toLocaleString("pt-BR", {
        dateStyle: "short",
        timeStyle: "short",
      });
      const button = el(
        "button",
        { type: "button" },
        el("span", { textContent: `${date}, retirada às ${order.pickup_time}` }),
        el("span", { textContent: STATUS[order.status] }),
        el("strong", { textContent: money(order.total_cents) })
      );
      button.onclick = () => {
        showAlert();
        showOrder(order);
      };
      return el("li", {}, button);
    })
  );
  $("history-empty").hidden = visible.length > 0;
}

async function loadHistory() {
  const results = await Promise.allSettled(readHistory().map((id) => request(`/orders/${id}`)));
  const loaded = results.filter((r) => r.status === "fulfilled").map((r) => r.value);
  const known = new Set(orders.map((order) => order.id));
  orders = [...orders, ...loaded.filter((order) => !known.has(order.id))];
  renderHistory();
}

/* Início */

$("filter").onchange = renderHistory;
$("order-form").onsubmit = (event) => {
  event.preventDefault();
  if (validateForm()) withButton($("submit"), submitOrder);
};

async function start() {
  renderHistory();
  try {
    const menu = await request("/menu");
    products = menu.products;
    maxQuantity = menu.max_quantity;
    $("pickup-time").replaceChildren(
      el("option", { value: "", textContent: "Escolha um horário" }),
      ...menu.pickup_times.map((time) => el("option", { value: time, textContent: time }))
    );
    renderMenu();
  } catch (error) {
    $("menu").replaceChildren(el("p", { className: "error", textContent: error.message }));
  }
  await loadHistory();
}

start();
