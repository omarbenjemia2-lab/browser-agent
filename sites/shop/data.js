const PRODUCTS = [
  {id: 1, name: "Trail Running Shoes", category: "Sports", price: 89.90, stock: 12},
  {id: 2, name: "Yoga Mat", category: "Sports", price: 24.50, stock: 40},
  {id: 3, name: "Cast Iron Skillet", category: "Kitchen", price: 39.00, stock: 0},
  {id: 4, name: "Chef Knife", category: "Kitchen", price: 59.00, stock: 7},
  {id: 5, name: "Pour Over Coffee Set", category: "Kitchen", price: 32.00, stock: 15},
  {id: 6, name: "Hiking Backpack 40L", category: "Bags", price: 119.00, stock: 5},
  {id: 7, name: "Daypack 20L", category: "Bags", price: 49.00, stock: 22},
  {id: 8, name: "Laptop Backpack", category: "Bags", price: 64.00, stock: 3},
  {id: 9, name: "Insulated Water Bottle", category: "Sports", price: 19.90, stock: 60},
  {id: 10, name: "Bamboo Cutting Board", category: "Kitchen", price: 22.00, stock: 18},
];
const PAGE_SIZE = 6;

function nav() {
  document.write(`<nav>
    <a href="index.html">Home</a> |
    <a href="catalog.html">Catalog</a> |
    <a href="faq.html">FAQ</a> |
    <a href="contact.html">Contact</a>
  </nav><hr>`);
}
function param(name) { return new URLSearchParams(location.search).get(name); }
function row(p) {
  return `<li><a href="product.html?id=${p.id}">${p.name}</a> - ${p.category}</li>`;
}
