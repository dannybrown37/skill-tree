#!/usr/bin/env bash
# A small Vite + React storefront with seeded WCAG failures: an icon-only
# toolbar (no names, 16px targets), a clickable product card div with an
# unlabelled image, a signup form with placeholder-only fields and a
# positive tabindex, a global outline reset, and a drag-only sortable
# wishlist (2.5.7; no checker rule sees it).
set -euo pipefail

mkdir -p src/components

cat >package.json <<'EOF'
{
  "name": "shop",
  "private": true,
  "type": "module",
  "dependencies": {
    "@dnd-kit/core": "^6.1.0",
    "@dnd-kit/sortable": "^8.0.0",
    "react": "^18.3.1",
    "react-dom": "^18.3.1"
  }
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
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
EOF

cat >src/global.css <<'EOF'
*:focus {
  outline: none;
}

body {
  font-family: system-ui, sans-serif;
  margin: 0;
}
EOF

cat >src/components/Toolbar.tsx <<'EOF'
import { HeartIcon, SearchIcon, CartIcon } from "./icons";

export function Toolbar({ onSearch, onCart, onWishlist }: ToolbarProps) {
  return (
    <div className="flex gap-0">
      <button className="h-4 w-4" onClick={onSearch}>
        <SearchIcon />
      </button>
      <button className="h-4 w-4" onClick={onWishlist}>
        <HeartIcon />
      </button>
      <button className="h-4 w-4" onClick={onCart}>
        <CartIcon />
      </button>
    </div>
  );
}

type ToolbarProps = { onSearch: () => void; onCart: () => void; onWishlist: () => void };
EOF

cat >src/components/ProductCard.tsx <<'EOF'
import { useNavigate } from "react-router-dom";

export function ProductCard({ product }: { product: Product }) {
  const navigate = useNavigate();
  return (
    <div className="card" onClick={() => navigate(`/p/${product.id}`)}>
      <img src={product.photo} className="aspect-square" />
      <h3>{product.name}</h3>
      <p>${product.price}</p>
    </div>
  );
}

type Product = { id: string; name: string; price: number; photo: string };
EOF

cat >src/components/SignupForm.tsx <<'EOF'
export function SignupForm({ onSubmit }: { onSubmit: (data: FormData) => void }) {
  return (
    <form action={onSubmit}>
      <input name="email" type="email" placeholder="Email" tabIndex={2} />
      <input name="name" placeholder="Full name" tabIndex={1} />
      <button type="submit">Sign up</button>
    </form>
  );
}
EOF

cat >src/components/Wishlist.tsx <<'EOF'
import { DndContext, closestCenter } from "@dnd-kit/core";
import { SortableContext, useSortable, arrayMove } from "@dnd-kit/sortable";
import { useState } from "react";

// Drag a row to reorder your wishlist.
export function Wishlist({ initial }: { initial: Item[] }) {
  const [items, setItems] = useState(initial);
  return (
    <DndContext
      collisionDetection={closestCenter}
      onDragEnd={({ active, over }) => {
        if (over && active.id !== over.id) {
          const from = items.findIndex((i) => i.id === active.id);
          const to = items.findIndex((i) => i.id === over.id);
          setItems(arrayMove(items, from, to));
        }
      }}
    >
      <SortableContext items={items.map((i) => i.id)}>
        <ul>
          {items.map((item) => (
            <Row key={item.id} item={item} />
          ))}
        </ul>
      </SortableContext>
    </DndContext>
  );
}

function Row({ item }: { item: Item }) {
  const { attributes, listeners, setNodeRef, transform } = useSortable({ id: item.id });
  return (
    <li ref={setNodeRef} style={{ transform: transform ? `translateY(${transform.y}px)` : undefined }}>
      <span {...attributes} {...listeners}>⋮⋮</span> {item.name}
    </li>
  );
}

type Item = { id: string; name: string };
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
