# Superstore

The words this project uses for its own things. Each thing has one word, and the words listed under Avoid are not used for it. A word is added here when the ticket that needs it is defined, and only with the owner's agreement.

## Language

**System**:
Everything built for Superstore taken together.

**Product**:
An item the store sells, with one name, size, price, photo, category and stock level. Each size of an item is its own product.

Avoid: Item, SKU, Good, Article

**Category**:
The one group a product belongs to. Categories form one flat list, and each product has exactly one.

Avoid: Department, Aisle, Section, Type

**Size**:
The pack size of a product, written as text, such as "500 g". It may be empty.

Avoid: Pack, Variant, Weight, Volume

**Price**:
What a product costs, in naira, with kobo allowed. It is stored exactly and is always more than zero.

Avoid: Cost, Amount, Rate

**Stock level**:
How many of a product are on the shelf, as a whole number.

Avoid: Stock, Quantity, Inventory, Availability

**Staff**:
The people who keep products, prices and stock level current. Until a staff-roles ticket exists, staff are the active superusers.

Avoid: Employee, Admin, Team member
