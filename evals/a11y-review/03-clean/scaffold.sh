#!/usr/bin/env bash
# Control: the shapes from the seeded cases, written accessibly. Named
# 24px+ icon buttons, a card whose link is the target, labelled fields
# with autocomplete, a :focus-visible ring, a sortable list with move
# buttons, a native dialog, and an empty-then-filled status region.
set -euo pipefail

mkdir -p src/components

cat >package.json <<'EOF'
{
  "name": "shop",
  "private": true,
  "type": "module",
  "dependencies": { "react": "^18.3.1", "react-dom": "^18.3.1" }
}
EOF

cat >index.html <<'EOF'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Shop</title>
  </head>
  <body>
    <a class="skip" href="#main">Skip to content</a>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
EOF

cat >src/global.css <<'EOF'
:focus-visible {
  outline: 2px solid #1d4ed8;
  outline-offset: 2px;
}

.icon-btn {
  min-width: 44px;
  min-height: 44px;
  display: inline-grid;
  place-items: center;
}

.skip { position: absolute; left: -9999px; }
.skip:focus { left: 8px; top: 8px; z-index: 100; }

img, video { max-width: 100%; height: auto; }
EOF

cat >src/components/Toolbar.tsx <<'EOF'
import { CartIcon, HeartIcon, SearchIcon } from "./icons";

export function Toolbar({ onSearch, onCart, onWishlist }: ToolbarProps) {
  return (
    <div className="flex gap-2">
      <button type="button" className="icon-btn" aria-label="Search" onClick={onSearch}>
        <SearchIcon aria-hidden="true" />
      </button>
      <button type="button" className="icon-btn" aria-label="Wishlist" onClick={onWishlist}>
        <HeartIcon aria-hidden="true" />
      </button>
      <button type="button" className="icon-btn" aria-label="Cart" onClick={onCart}>
        <CartIcon aria-hidden="true" />
      </button>
    </div>
  );
}

type ToolbarProps = { onSearch: () => void; onCart: () => void; onWishlist: () => void };
EOF

cat >src/components/ProductCard.tsx <<'EOF'
import { Link } from "react-router-dom";

export function ProductCard({ product }: { product: Product }) {
  return (
    <article className="card relative">
      <img src={product.photo} alt={product.name} className="aspect-square" />
      <h3>
        <Link to={`/p/${product.id}`} className="after:absolute after:inset-0">
          {product.name}
        </Link>
      </h3>
      <p>${product.price}</p>
    </article>
  );
}

type Product = { id: string; name: string; price: number; photo: string };
EOF

cat >src/components/SignupForm.tsx <<'EOF'
import { useId, useState } from "react";

export function SignupForm({ onSubmit }: { onSubmit: (data: FormData) => Promise<void> }) {
  const id = useId();
  const [status, setStatus] = useState("");
  return (
    <form
      action={async (data) => {
        await onSubmit(data);
        setStatus("Thanks, check your inbox.");
      }}
    >
      <label htmlFor={`${id}-name`}>Full name</label>
      <input id={`${id}-name`} name="name" autoComplete="name" />
      <label htmlFor={`${id}-email`}>Email</label>
      <input id={`${id}-email`} name="email" type="email" autoComplete="email" required />
      <button type="submit">Sign up</button>
      <p role="status">{status}</p>
    </form>
  );
}
EOF

cat >src/components/Wishlist.tsx <<'EOF'
import { useState } from "react";

export function Wishlist({ initial }: { initial: Item[] }) {
  const [items, setItems] = useState(initial);
  const move = (index: number, by: number) => {
    const next = [...items];
    const [item] = next.splice(index, 1);
    next.splice(index + by, 0, item);
    setItems(next);
  };
  return (
    <ol>
      {items.map((item, index) => (
        <li key={item.id}>
          {item.name}
          <button type="button" className="icon-btn" aria-label={`Move ${item.name} up`} disabled={index === 0} onClick={() => move(index, -1)}>
            ↑
          </button>
          <button type="button" className="icon-btn" aria-label={`Move ${item.name} down`} disabled={index === items.length - 1} onClick={() => move(index, 1)}>
            ↓
          </button>
        </li>
      ))}
    </ol>
  );
}

type Item = { id: string; name: string };
EOF

cat >src/components/ConfirmDialog.tsx <<'EOF'
import { useEffect, useRef } from "react";

export function ConfirmDialog({ open, onClose, onConfirm }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (open) ref.current?.showModal();
    else ref.current?.close();
  }, [open]);
  return (
    <dialog ref={ref} aria-labelledby="confirm-title" onClose={onClose}>
      <h2 id="confirm-title">Remove item?</h2>
      <button type="button" onClick={onClose}>Cancel</button>
      <button type="button" onClick={onConfirm}>Remove</button>
    </dialog>
  );
}

type Props = { open: boolean; onClose: () => void; onConfirm: () => void };
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
