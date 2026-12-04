// Pop-ups: log out confirmation, and order confirmation for
// "Buy Now" (menu) and "Place Order" (cart)

document.addEventListener("DOMContentLoaded", () => {
    // Every pop-up closes on its Cancel button or by clicking the dark backdrop
    document.querySelectorAll("dialog").forEach((d) => {
        d.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => d.close()));
        d.addEventListener("click", (e) => { if (e.target === d) d.close(); });
    });

    // Log out confirmation
    const logoutDialog = document.getElementById("logout-dialog");
    const logoutButton = document.querySelector("[data-logout]");
    if (logoutDialog && logoutButton) {
        logoutButton.addEventListener("click", () => logoutDialog.showModal());
    }

    const dialog = document.getElementById("order-dialog");
    if (!dialog) return;  // only exists when logged in

    const form = dialog.querySelector("form");
    const tbody = dialog.querySelector("tbody");
    const totalCell = dialog.querySelector(".total");
    const hidden = dialog.querySelector(".hidden-fields");
    const heading = dialog.querySelector("h2");
    const subtitle = dialog.querySelector("p.muted");
    const confirmButton = dialog.querySelector("button[type=submit]");

    // The same pop-up is reused for ordering and for adding to cart
    const TEXT = {
        order: {
            heading: "Confirm Your Order",
            subtitle: "Please review your items before placing the order.",
            confirm: "Confirm Order",
        },
        cart: {
            heading: "Add to Cart?",
            subtitle: "This item will be added to your cart. You can still change it before ordering.",
            confirm: "Add to Cart",
        },
    };

    const peso = (n) => "₱" + Number(n).toLocaleString("en-PH", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    function cell(text, className) {
        const td = document.createElement("td");
        td.textContent = text;
        if (className) td.className = className;
        return td;
    }

    // items: [{name, price, quantity}], fields: hidden inputs to send with the form
    function openDialog(action, items, fields, mode = "order") {
        form.action = action;
        heading.textContent = TEXT[mode].heading;
        subtitle.textContent = TEXT[mode].subtitle;
        confirmButton.textContent = TEXT[mode].confirm;
        tbody.replaceChildren();
        hidden.replaceChildren();

        let total = 0;
        for (const item of items) {
            const subtotal = item.price * item.quantity;
            total += subtotal;
            const tr = document.createElement("tr");
            tr.append(
                cell(item.name),
                cell(peso(item.price), "right"),
                cell(item.quantity, "right"),
                cell(peso(subtotal), "right"),
            );
            tbody.append(tr);
        }
        totalCell.textContent = peso(total);

        for (const [name, value] of Object.entries(fields)) {
            const input = document.createElement("input");
            input.type = "hidden";
            input.name = name;
            input.value = value;
            hidden.append(input);
        }
        dialog.showModal();
    }

    // Menu: Buy Now and Add to Cart
    document.querySelectorAll("[data-buy-now], [data-add-cart]").forEach((button) => {
        button.addEventListener("click", () => {
            const qtyInput = button.closest("form").querySelector("input[name=quantity]");
            if (!qtyInput.reportValidity()) return;
            const quantity = parseInt(qtyInput.value, 10);
            openDialog(
                button.dataset.action,
                [{ name: button.dataset.name, price: parseFloat(button.dataset.price), quantity }],
                { product_id: button.dataset.id, quantity },
                "addCart" in button.dataset ? "cart" : "order",
            );
        });
    });

    // Cart: Place Order
    const checkout = document.querySelector("[data-checkout]");
    if (checkout) {
        checkout.addEventListener("click", () => {
            openDialog(checkout.dataset.action, JSON.parse(checkout.dataset.items), {});
        });
    }
});
