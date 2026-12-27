# The query layer: design

The design of the typed queries of `sable-db`
([#30](https://github.com/SableLang/Clients/issues/30)). The prototype,
[QueryPrototypeTests.sb](../packages/sable-db/tests/QueryPrototypeTests.sb),
has the ten queries below with the SQL each becomes. What is not in the
prototype is marked as such.

## In short

1. **A predicate is an ordinary closure over an entity:**
   `orders.filter { $0.total > limit }`. It becomes SQL while the program is
   compiled.
2. **What has no SQL form is a compile error at that place** in the closure.
   Nothing is ever filtered in memory unnoticed. The way out is SQL text with
   bound values.
3. **An entity is a plain struct of its columns.** Its relationships are there
   in queries, and are no part of a value.
4. **A closure means in SQL what it means in Sable**, with `none`, with case
   and with an empty list too.
5. **A query is parts, not text.** The parts are made while compiling, and a
   dialect, which any package can add, spells them when the query runs.

## How a closure becomes SQL

A parameter's type conforms to `FromExpression` (Rikarin/Sable#1664), and the
compiler runs its `const init` with the closure's body as a typed tree:

```sable
struct Condition<T: Entity>: FromExpression {
    alias Function = (T) -> Bool
    const init(_ expression: Expression<(T) -> Bool>) throws(ExpressionError) { … }
}
```

- **A field** is found by its name and the type that declares it, which says
  its column. So `$0.customer?.fullName` finds `full_name` of `customers`.
- **What the closure captures** (`limit`) cannot be read while compiling. It is
  kept as a part, and bound when the query runs. Values are never text.
- **A call to a function of the program** has no SQL form:

  ```
  error[S3213]: this has no SQL form
     | orders.filter { mine($0.id) }
     |                 ^^^^^^^^^^^
  ```

### While compiling, and at run time

| While compiling | At run time |
|---|---|
| each closure into parts, with its joins | values bound, a list with as many placeholders as it has then |
| a whole query of a fixed shape, as one constant | the parts put into text by the dialect |
| | queries put together with `if`, from closures translated already |

The text is not made for each database while compiling. That would fix the
databases when a program is built, and leave a package no way to add one. What
is left for run time is joining strings, which has not been measured
([#33](https://github.com/SableLang/Clients/issues/33) asks for a benchmark).

A dialect says how a name is quoted, a placeholder written, two values compared
where either may be NULL, and a function called. One feature a database lacks
is then an error when the query runs, not while compiling.

### It means what it means in Sable

| In Sable | In SQL |
|---|---|
| `$0.email == none` | `email IS NULL` |
| `$0.email == other`, either optional | `email IS ?` on SQLite, `IS NOT DISTINCT FROM $1` on PostgreSQL |
| `$0.email != other` | the same with `NOT`, so a NULL is not another's equal |
| `$0.name.hasPrefix(start)`, `contains` | `instr`, `strpos`, `starts_with`: exact in case, and `%` is only a character. `LIKE` is neither on SQLite |
| `ids.contains($0.id)` | `id IN (…)`, and false for an empty list, also under `!` |

As `==` never gives NULL, and Sable does not compare optionals with `<`, a
condition is true or false and never SQL's third value.

What still differs, and is to be documented: overflow, division by zero, the
order of text, and the type a sum has.

## Entities

```sable
@entity(table: "orders")
@derive(Serializable)
struct Order {
    @key(.OnInsert)
    var id: Int
    var customerId: Int?
    var total: Int
    var isPaid: Bool

    @belongsTo("customerId")
    var customer: Customer? => inQuery()

    @hasMany("orderId")
    var lines: Many<Line> => inQuery()
}
```

`@entity` is a generator, which writes a `const fn entityModel()` with the
table, the columns and the relationships. A column is a stored field, named in
snake case (`isPaid` is `is_paid`) unless `@column(name:)` or
`naming: .AsWritten` says otherwise. The comment of
[Entity](../packages/sable-db/src/Entity.sb) has all the attributes: keys,
values the database makes, a version, an `@embeddable` struct as several
columns, and a type of the program's stored as another.

A mistake is a compile error at its field or property. No key, a type no
column holds, two fields with one column, a relationship by a field that is
not there or is of another type than the key: each has a case under
`packages/sable-db/generators/tests/`.

Relationships are computed properties, written out. A generator could have
made them from an attribute, but then nothing in the source would say that
`order.customer` is there. They are used in a query's closures alone.

**Why relationships are no fields.** A field `customer` has to be something
when the customer was not loaded. If it is `none`, "not loaded" and "has none"
look the same, and an empty `lines` is a wrong answer without an error. So a
value has its columns only, and what was loaded with it is beside it in the
result: `(Order, Customer?)`, or `(Order, Line[])`, as `RowStream.decode` and
`decodeGroups` give already. Loading is
[#34](https://github.com/SableLang/Clients/issues/34)'s.

**What it costs.** `order.customer` on a value compiles, and traps with a
message, as Sable has no way to say that a member is for expressions alone
(Rikarin/Sable#6507).

A nullable key gives an optional relationship and a `LEFT JOIN`, any other a
`JOIN`. A relationship named twice in a query is joined once.

## Results

- `rows()`: whole entities.
- `select { … }`: one column, or any `Serializable` struct by its initializer,
  whose labels name the columns.
- `group(by:)` gives groups, whose `filter` is `HAVING` and whose `select` may
  use the key and aggregates only. A column that is neither has no place to be
  written, so that error of SQL's cannot be made.
- `count()` and the like: one value.

A tuple is no result, as it has no names for its columns.

## The ten queries

```sable
// 1. Filter, order, page.
orders.filter { $0.total > limit && !$0.isPaid }.orderBy({ $0.total }, descending: true).page(1, from: 1).rows()

// 2. None, and a value that may be none.
customers.filter { $0.email == none }.count()
customers.filter { $0.email == email }.count()

// 3. Chosen columns, one of them of a relationship.
orders.orderBy { $0.id }.select { Summary(id: $0.id, customer: $0.customer?.fullName ?? "nobody") }

// 4. Text.
customers.filter { $0.fullName.hasPrefix(start) || $0.fullName.contains("_%") }.orderBy { $0.id }.rows()

// 5. A list.
orders.filter { ids.contains($0.id) }.count()

// 6. The one of a relationship.
orders.filter { $0.customer?.fullName == name }.count()

// 7. The many of a relationship.
orders.filter { $0.lines.contains { $0.part == part } && $0.lines.count() < 2 }.count()

// 8. Put together at run time, with SQL of the program's.
var query = from(Order.self)
if let least = least {
    query = query.filter { $0.total > least }
}
query = query.filter(sql: ["\"t\".\"is_paid\" = ", ""], [1])

// 9. One value, computed.
orders.orderBy({ $0.total }, descending: true).page(1).select { $0.total + 1 }

// 10. A grouped join.
orders
    .group(by: { $0.customer?.fullName })
    .filter { $0.sum { $0.total } >= least }
    .orderBy({ $0.sum { $0.total } }, descending: true)
    .select { CustomerTotal(customer: $0.key, orders: $0.count(), total: $0.sum { $0.total }) }
```

The last on PostgreSQL:

```sql
SELECT "t_customer"."full_name" AS "customer", count(*) AS "orders", sum("t"."total") AS "total"
FROM "orders" "t" LEFT JOIN "customers" "t_customer" ON "t_customer"."id" = "t"."customer_id"
GROUP BY "t_customer"."full_name"
HAVING (sum("t"."total") >= $1)
ORDER BY sum("t"."total") DESC
```

The tests run all ten on SQLite, and compare the PostgreSQL text of all but the
eighth. Those, but for the sixth, were also run once by hand on PostgreSQL 19,
the first and the fourth with the `id` alone, and gave the same rows.

Not in the prototype: joins that are no relationship (a closure over two rows,
`{ $0.customerId == $1.id }`, does reach the library), subqueries as values,
set operations, window functions, writing, and reading rows as they come.

## What others do

| | A predicate is | Compared with this |
|---|---|---|
| EF Core | a C# lambda, translated at run time | the same form. What cannot be translated is an error only when it runs |
| Diesel | operators on column types | checked while compiling, with a type for each column and long errors |
| SeaORM | named methods, `Column::Total.gt(100)` | needs nothing of the compiler, and is wordier |
| GRDB | operators on columns, in Swift | SQL is made at run time, and columns are declared beside the fields |
| jOOQ | methods on classes generated from the schema | follows SQL closely, and the database comes first |

The form is EF Core's. The check while compiling is what Diesel has, without a
second set of names for the columns.

## Gaps in Sable

- Rikarin/Sable#6503: a constant that uses an entity's type fails `sable check`
  where `Entity` refines `Serializable`. Worked around
  ([#93](https://github.com/SableLang/Clients/issues/93)).
- Rikarin/Sable#6507: a member for expressions alone, as above.
- Rikarin/Sable#6506: a generator's cases do not resolve the types of its own
  library. Worked around
  ([#95](https://github.com/SableLang/Clients/issues/95)).
