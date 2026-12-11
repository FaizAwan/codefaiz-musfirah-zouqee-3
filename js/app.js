// Static preview logic for Zouqee. Products are demo data stored in memory;
// the cart and the user list persist in localStorage.
const PRODUCTS = [
  { id: 1, name: 'Ivory Tassel Kaftan Set', category: 'women', sub: 'Pret', price: 6490, discount: 10, sizes: ['S','M','L','XL'], img: 'static/images/uploaded_media_1_1796889419958.png', desc: 'Relaxed ivory cotton kaftan finished with handcrafted multicolor tassels.' },
  { id: 2, name: 'Blush Collared Tunic', category: 'women', sub: 'Essentials', price: 4290, discount: 0, sizes: ['XS','S','M','L','XL'], img: 'static/images/uploaded_media_2_1796889419958.jpg', desc: 'Minimalist blush-pink tunic crafted from breathable crepe.' },
  { id: 3, name: 'Lilac Organza Embroidered Suit', category: 'women', sub: 'Luxury Pret', price: 11990, discount: 15, sizes: ['S','M','L'], img: 'static/images/uploaded_media_3_1796889419958.jpg', desc: 'Lilac ensemble with floral organza dupatta and tonal embroidery.' },
  { id: 4, name: 'Sky Floral Lawn 3-Piece', category: 'women', sub: 'Unstitched & Pret', price: 7890, discount: 10, sizes: ['S','M','L','XL'], img: 'static/images/uploaded_media_4_1796889419958.jpg', desc: 'Breezy sky-blue printed lawn kurta with a sheer dupatta.' },
  { id: 5, name: 'Obsidian Textured Kurta', category: 'men', sub: 'Formal Kurta', price: 5490, discount: 10, sizes: ['S','M','L','XL'], img: 'static/images/uploaded_media_6_1796889419958.png', desc: 'Deep black textured cotton kurta with tonal embroidery.' },
  { id: 6, name: 'Irish Linen Farshi Kurta', category: 'men', sub: 'Signature Linen', price: 8490, discount: 15, sizes: ['M','L','XL'], img: 'static/images/uploaded_media_8_1796889419958.jpg', desc: 'Premium Irish linen Farshi look in warm ivory.' },
  { id: 7, name: 'Midnight Band-Collar Kurta', category: 'men', sub: 'Evening Wear', price: 5790, discount: 0, sizes: ['S','M','L','XL'], img: 'static/images/uploaded_media_9_1796889419958.jpg', desc: 'Jet-black band-collar kurta with a clean modern cut.' },
  { id: 8, name: 'Mist Blue Casual Shalwar Kameez', category: 'men', sub: 'Everyday', price: 4990, discount: 0, sizes: ['S','M','L','XL'], img: 'static/images/uploaded_media_11_1796889419958.png', desc: 'Soft mist-blue cotton shalwar kameez for all-day comfort.' }
];

let currentProduct = null;
const $ = (id) => document.getElementById(id);
const fmt = (n) => 'PKR ' + n.toLocaleString('en-US');
const finalPrice = (p) => Math.round(p.price * (100 - p.discount) / 100);

function getCart() { return JSON.parse(localStorage.getItem('zq_cart') || '[]'); }
function saveCart(c) { localStorage.setItem('zq_cart', JSON.stringify(c)); updateCount(); }
function updateCount() {
  $('cartCount').textContent = getCart().reduce((s, i) => s + i.qty, 0);
}

function show(screen, category) {
  document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
  const id = 'screen-' + screen;
  if ($(id)) $(id).classList.add('active');
  if (screen === 'catalog') renderCatalog(category || 'women');
  if (screen === 'cart') renderCart();
  window.scrollTo(0, 0);
}

function productCard(p) {
  return `<div class="product-card">
    <a href="#" onclick="openProduct(${p.id});return false;"><img src="${p.img}" alt="${p.name}" style="height:350px;object-fit:cover;object-position:top center;"></a>
    <div class="product-info"><div>
      <div class="product-sub">${p.sub}</div>
      <a href="#" class="product-title" onclick="openProduct(${p.id});return false;">${p.name}</a>
      <div class="product-price">${fmt(finalPrice(p))}
        ${p.discount ? `<span style="text-decoration:line-through;color:var(--text-muted);font-weight:400;font-size:.82rem;margin-left:6px;">${fmt(p.price)}</span>` : ''}
      </div>
    </div>
    <button class="btn btn-outline" style="padding:9px 14px;font-size:.8rem;" onclick="openProduct(${p.id})">View &amp; Order</button>
    </div></div>`;
}

function renderHome() {
  $('homeGrid').innerHTML = PRODUCTS.slice(0, 4).map(productCard).join('');
}

function renderCatalog(cat) {
  const list = PRODUCTS.filter(p => p.category === cat);
  $('catalogTitle').textContent = cat === 'women' ? "Women's Wear" : "Men's Wear";
  $('catalogCount').textContent = list.length + ' Pieces';
  $('catalogGrid').innerHTML = list.map(productCard).join('');
}

function openProduct(id) {
  currentProduct = PRODUCTS.find(p => p.id === id);
  const p = currentProduct;
  $('pImg').src = p.img;
  $('pImg').alt = p.name;
  $('pSub').textContent = p.category.toUpperCase() + ' • ' + p.sub;
  $('pName').textContent = p.name;
  $('pPrice').textContent = fmt(finalPrice(p));
  $('pDesc').textContent = p.desc;
  $('pSize').innerHTML = p.sizes.map(s => `<option>${s}</option>`).join('');
  $('pQty').value = 1;
  show('product');
}

function addToCart(buyNow) {
  const qty = Math.max(1, Math.min(10, parseInt($('pQty').value, 10) || 1));
  const size = $('pSize').value;
  const cart = getCart();
  const hit = cart.find(i => i.id === currentProduct.id && i.size === size);
  if (hit) hit.qty += qty; else cart.push({ id: currentProduct.id, size, qty });
  saveCart(cart);
  if (buyNow) show('cart'); else alert(currentProduct.name + ' added to your cart.');
}

function renderCart() {
  const cart = getCart();
  if (!cart.length) {
    $('cartBody').innerHTML = '<div style="text-align:center;padding:64px 20px;border:1px solid var(--border);border-radius:var(--radius);"><h3>Your cart is empty</h3></div>';
    return;
  }
  let total = 0;
  const rows = cart.map((i, idx) => {
    const p = PRODUCTS.find(x => x.id === i.id);
    const sub = finalPrice(p) * i.qty;
    total += sub;
    return `<tr>
      <td><strong>${p.name}</strong></td><td>${i.size}</td><td>${fmt(finalPrice(p))}</td><td>${i.qty}</td>
      <td><strong>${fmt(sub)}</strong></td>
      <td><button style="background:none;border:none;text-decoration:underline;cursor:pointer;" onclick="removeItem(${idx})">Remove</button></td></tr>`;
  }).join('');
  const delivery = total >= 5000 ? 0 : 145;
  $('cartBody').innerHTML = `<div class="table-wrap"><table>
    <thead><tr><th>Item</th><th>Size</th><th>Price</th><th>Qty</th><th>Subtotal</th><th></th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <div style="margin-top:24px;text-align:right;">
      <p>Delivery: ${delivery ? fmt(delivery) : 'FREE'}</p>
      <h3>Total: ${fmt(total + delivery)}</h3>
      <button class="btn btn-primary" style="margin-top:12px;" onclick="checkout()">Checkout</button>
    </div>`;
}

function removeItem(idx) { const c = getCart(); c.splice(idx, 1); saveCart(c); renderCart(); }
function checkout() {
  saveCart([]);
  alert('Thank you! Your demo order was placed. In the full app this is saved to PostgreSQL and a confirmation email is sent.');
  show('home');
}

function getUsers() { return JSON.parse(localStorage.getItem('zq_users') || '[{"name":"Ayesha Khan","email":"customer@gmail.com","pass":"customer123"}]'); }
function setUsers(u) { localStorage.setItem('zq_users', JSON.stringify(u)); }

function login(e) {
  e.preventDefault();
  const email = $('lEmail').value.trim().toLowerCase();
  const pass = $('lPass').value;
  const user = getUsers().find(u => u.email === email && u.pass === pass);
  if (user) {
    localStorage.setItem('zq_user', user.name);
    $('loginError').classList.add('hidden');
    alert('Welcome back, ' + user.name + '.');
    show('home');
  } else {
    $('loginError').textContent = 'Invalid email or password.';
    $('loginError').classList.remove('hidden');
  }
}

function register(e) {
  e.preventDefault();
  const users = getUsers();
  const email = $('rEmail').value.trim().toLowerCase();
  if (users.find(u => u.email === email)) { alert('An account with this email already exists.'); return; }
  users.push({ name: $('rName').value.trim(), email, pass: $('rPass').value });
  setUsers(users);
  alert('Account created. Please sign in.');
  show('login');
}

document.addEventListener('DOMContentLoaded', () => { renderHome(); updateCount(); });