# The query layer: design

The typed queries of `sable-db`: how they are made and what they mean. Reading
([#32](https://github.com/SableLang/Clients/issues/32),
[#33](https://github.com/SableLang/Clients/issues/33)), loading relationships
([#34](https://github.com/SableLang/Clients/issues/34)), writing
([#35](https://github.com/SableLang/Clients/issues/35)), reading a database's
schema ([#36](https://github.com/SableLang/Clients/issues/36)) and migrations
([#37](https://github.com/SableLang/Clients/issues/37)) are built.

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
databases when a program is built, and leave a package no way to add one. Making
it costs little next to running it. The same two reads of a table in SQLite's
memory, one row by its key and 1,000 rows:

| | One row | 1,000 rows |
|---|---|---|
| `Sable.Data`, the SQL given | 2.4 µs | 510 µs |
| this query layer | 3.3 µs | 385 µs |
| ADO.NET (`Microsoft.Data.Sqlite`), the SQL given | 2.9 µs | 390 µs |
| EF Core 11.0.1, a compiled query, not tracked | 5.5 µs | 530 µs |

One row is for the most part the way to SQLite and back, so `sable-sqlite`
runs a query that was quick the last time where it is asked for, and not on
another thread. Making the text is 0.8 µs of this layer's 3.3 µs. Of 1,000 rows,
this layer decodes with a decoder that knows its columns' order; what is left
is largely what `Sable.Data` does for each row
([Rikarin/Sable#6513](https://github.com/Rikarin/Sable/issues/6513)).

These are medians on an Apple silicon Mac busy with other work, of runs that
alternated. This layer and ADO.NET are level for 1,000 rows: the difference is
less than that between two runs.
Sable's are `sable bench -p sable-db --counters`; EF Core's program is in
[#33](https://github.com/SableLang/Clients/issues/33).

A dialect says how a name is quoted, a placeholder written, two values compared
where either may be NULL, and a function called. One feature a database lacks
is then an error when the query runs, not while compiling. `SqlDialects` finds
one by the driver's name, and `SqlDialects.register` adds one.

### It means what it means in Sable

| In Sable | In SQL |
|---|---|
| `$0.email == none` | `email IS NULL` |
| `$0.email == other`, a value | `email = $1 AND email IS NOT NULL`, or `email IS NULL` where the value is none. An index on it is used |
| `$0.email == $0.name`, two columns | `IS` on SQLite, `IS NOT DISTINCT FROM` on PostgreSQL |
| `$0.email != other` | the same with `NOT`, so a NULL is not another's equal |
| `$0.name.hasPrefix(start)`, `contains` | `instr`, `strpos`, `starts_with`: exact in case, and `%` is only a character. `LIKE` is neither on SQLite |
| `ids.contains($0.id)` | `id IN (…)`, and false for an empty list, also under `!` |

As `==` never gives NULL, and Sable does not compare optionals with `<`, a
condition is true or false and never SQL's third value.

Nor do the databases agree with each other, so a query says what they would
decide: a none is ordered before any value, on both.

What still differs:

- Overflow and division by zero are the database's: SQLite gives NULL for a
  division by zero, PostgreSQL an error.
- How text is ordered, and `<` of two texts, is the database's collation.
- `lowercased()` and `uppercased()` change only ASCII's letters on SQLite.
- SQLite computes with a `Decimal` as floating point, and stores it so in a
  `NUMERIC` column, so past 15 digits it is not exact. One that is only stored
  and read is, in a `TEXT` column.
- A query's `contains` finds no none, also where the query has one.
- What a query is ordered and paged by comes last, wherever it is written:
  `page(10).filter { … }` is a page of what is filtered.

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
`decodeGroups` give too. "Loading relationships" says how.

**What it costs.** `order.customer` on a value compiles, and traps with a
message, as Sable has no way to say that a member is for expressions alone
(Rikarin/Sable#6507).

A nullable key gives an optional relationship and a `LEFT JOIN`, any other a
`JOIN`. A relationship named twice in a query is joined once.

## Results

- `rows()`: whole entities.
- `select { … }`: one value, or any `Serializable` struct by its initializer,
  whose labels name the columns. A field of it may be a struct made so too, or
  a whole row: `select { Sale(order: $0, customer: $0.customer) }` reads both,
  and the customer is none where there is none.
- `group(by:)` gives groups, whose `filter` is `HAVING` and whose `select` may
  use the key and aggregates only. A column that is neither has no place to be
  written, so that error of SQL's cannot be made.
- `join` and `leftJoin`: rows of two tables that no relationship links, with a
  parameter for each.
- `count()`, `exists()`, `sum`, `min`, `max` and `average`: one value.
- `union`, `unionAll`, `intersect` and `except` of two selections.

Each is a `Selection`, which `all`, `first`, `only` and `stream` run on a
connection or a data source. Another query may ask whether it contains a value.

A tuple is no result, as it has no names for its columns.

## Loading relationships

```sable
let found = try await orders
    .filter { $0.total > least }
    .include { $0.customer }                                  // Customer?
    .includeMany { $0.lines }                                 // Line[]
    .all(on: source)
for (order, customer, lines) in found { … }

// Filtered and ordered, and with what belongs to those: any query of the entity.
orders.includeMany({ $0.lines }, lines.filter { $0.isOpen }.orderBy { $0.place }.include { $0.part })   // (Order, (Line, Part)[])

// One further on, without what is between.
lines.include { $0.order.customer }                           // (Line, Customer?)
```

They come last, as `select` does, up to four in a query and any number deep.
`all`, `first` and `only` run it.

**How they are loaded** is the caller's to say, by `by: .Join` or `by: .Query`:

| | `.Join`: in the same statement | `.Query`: a statement for each relationship |
|---|---|---|
| `include` | **the default** | the rows' keys are given to a second statement |
| `includeMany` | each row is sent once for each of its many; with two such relationships, once for each pair | **the default** |

- **The number of statements** does not depend on the number of rows: one, and
  one for each relationship that has its own, also for those within others. Only
  very many keys are split: more than half of what a statement may have values
  (16,383 on SQLite, 32,767 on PostgreSQL), or 500 where a key is of several
  columns. Where there are no rows, or no keys, nothing more is asked.
- **A page is of the rows**, also where many are joined to them: the page is a
  query within then. A page of what is loaded is an error, as it would be one
  of all the rows' together, and not of each one's.
- **Order:** the rows have the query's, and the many beside each that of their
  own query; without one, any.
- **Several statements** each see what is written by then. For all to see the
  same, run them in a transaction with `.RepeatableRead`. On a `DataSource` they
  have one connection.
- **A row whose other is missing** though it is never none, as a foreign key
  would not allow: with `.Join` the row is left out, as in any query, and with
  `.Query` it is an error.
- **Text as a key** that only the database finds equal, in a column that ignores
  case, is found with `.Join`, and is an error with `.Query`: never a row left
  out unnoticed.

**Nothing is loaded on first use.** `order.customer` could not say that it asks
the database, which is how a program comes to ask once for each row.

### What it costs

1,000 orders of 100 customers with three lines each, in SQLite's memory:

| | This layer | ADO.NET, the SQL given | EF Core, compiled |
|---|---|---|---|
| one order, its customer and lines | 10.3 µs | 8.9 µs | 20 µs |
| all, with the customers joined | 0.48 ms | 0.53 ms | 1.2 ms |
| all, with the lines by a query (the default) | 2.3 ms | 5.2 ms | 5.1 ms |
| all, with the lines joined | 2.3 ms | 2.0 ms | 6.7 ms |

Two are behind SQL and reading written by hand for ADO.NET: its join reads an
order's columns once where they are sent three times, and a statement for few
rows is as long in `Sable.Data` as in the database (Rikarin/Sable#6513). These
are `sable bench -p sable-db IncludesBench`, and the program in
[#34](https://github.com/SableLang/Clients/issues/34), in runs that alternated.

## Writing

```sable
let ada = try await insert(Customer(id: 0, name: "Ada", version: 1)).run(on: source)   // with its id
try await insert(lines).run(on: source)                      // all or none
try await update(ada).run(on: source)                        // version 2
try await delete(ada).run(on: source)
try await upsert(customer, by: { $0.email }).run(on: source)

try await orders.filter { $0.total > 5 }.set({ $0.isPaid }, to: true).set({ $0.count }, by: { $0.count + 1 }).run(on: source)
try await orders.filter { $0.customer?.name == name }.delete().run(on: source)
```

- **A write gives a new value**, with what the database made: a key, a
  default, a computed column, the next version. The one it was given stays as it
  is. A key marked `@key(.OnInsert)` is not taken from the value, whatever it
  is.
- **An update writes the whole row.** One of some columns is `set`, whose first
  closure names a column; anything else there is a compile error. A none for a
  column that is never none is an error when it runs, before anything is sent.
- **Another writer was first:** where a row to update or delete is not there as
  it was read, by its `@version` or because it is deleted, that is a
  `StaleRowError`, and none of what was written with it stays. An update by a
  query counts the versions up too, so that whoever has read a row finds out.
  An upsert does not ask for the version, and counts it up.
- **By a query** with a page or a relationship, the rows are those whose key is
  in the query. A closure for a new value uses its own row alone.
- **Several rows** are a batch, or one `INSERT` for up to 500 where a number the
  database counts up is their key and tells which is which. With values made by
  the database and any other key, each row is a statement of its own.

### A unit of work

```sable
let work = UnitOfWork()
let ada = work.insert(Customer(id: 0, name: "Ada", version: 1))
let order = work.insert(Order(id: 0, customerId: none, total: 5), of: { $0.customer }, ada)
work.delete(old)
try await work.commit(on: source)
order.value.customerId   // ada.value.id
```

Collected writes, done in one transaction: inserts, those others belong to
first, then updates, then deletes the other way around. A row that belongs to
one inserted with it is given that row, as its key is not there yet. Where the
commit throws, nothing is written and the work is as it was.

**Changes are not tracked,** not even as a choice. Entities are plain values, so
there is no object to watch, and a copy kept of each row read would cost all
reading for the few that write. What a program writes is what it says.

### What it costs

On a table in SQLite's memory, by rows with a key the database makes:

| | This layer | ADO.NET, the SQL given | EF Core |
|---|---|---|---|
| a row inserted, and deleted | 6.7 µs | 7.4 µs | 64 µs |
| a row updated | 2.1 µs | 2.6 µs | 45 µs |
| 1,000 rows inserted, and deleted by a query | 0.92 ms | 2.6 ms | 14 ms |
| 1,000 rows updated | 0.76 ms | 0.93 ms | 14 ms |

EF Core's are `SaveChangesAsync` with a new context for each. ADO.NET inserts a
row at a time, where this layer sends up to 500 in a statement. A single write
to a file is mostly the wait for the disk, for all three. These are
`sable bench -p sable-db WritesBench`, and the program in
[#35](https://github.com/SableLang/Clients/issues/35), in runs that alternated.

## A database's schema

```sable
let schema = try await DatabaseSchema.read(from: connection)
try File.write("schema.json", schema.text())
expect(try DatabaseSchema.parse(File.read("schema.json")) == schema)

for file in schema.entityFiles(module: "Shop") {
    try File.write("src/Shop/\(file.name)", file.text)
}
```

- **What is read:** tables with their columns, types, defaults, computed and
  counted columns, primary keys, `UNIQUE`, foreign keys, checks and indexes,
  also partial ones and those of expressions. Not views, triggers, sequences,
  comments, rights, or PostgreSQL's `EXCLUDE`. A partitioned table is one table.
- **It is one database's.** Types and expressions are kept as it says them, so
  the schemas of two kinds of database do not compare equal. `ColumnType` beside
  the type is what a program reads the column as.
- **The connection's own schema** is read, or those that are named. The order of
  things does not depend on when they were made, but that of a table's columns
  counts. SQLite keeps SQL as it was written, so there an index or a check
  written with other spaces is another.
- **SQLite does not tell** the names of keys, `UNIQUE` and foreign keys, so there
  are none. Its checks and expressions are found in the statement that made the
  table. A column whose declared type says nothing has none.
- **Another dialect** reads its own by `tables(of:in:)`; one that does not is a
  `.Usage` error.

**Entities made from it** are a start, to be changed by hand from then on:

- `order_lines` is `OrderLine`. Names in the singular are made by the endings of
  English words, and a wrong one is only a wrong name.
- A foreign key is a relationship on both sides. A table of two foreign keys and
  nothing else is one between the others too. A foreign key to columns that are
  not the other's key is none, as no relationship can say it.
- A type only its database has, such as `jsonb` or an enum, is a `String`, with a
  comment that says so.
- A table without a primary key, or a `UNIQUE` of columns that are never NULL, is
  no entity. Its file says so.
- Defaults are left to the database for keys alone. An insert gives every other
  column.

## Migrations

```bash
sable db --driver postgresql add "add customers"   # writes migrations/20261228103000_add_customers.sql, and .undo.sql
sable db list
sable db migrate
sable db undo
```

**A migration is an SQL file**, `<version>_<name>.sql`, with the way back beside
it in `<version>_<name>.undo.sql`: what is run is what was read in review. What
SQL cannot do is a `Migration` with `.Code`. A folder is for one kind of
database; a program for two has two.

**`add` compares the entities** with the schema the last migration left, which
`schema.json` in the folder has. It writes the SQL of the difference, for a
person to read and to change:

- What loses data or may fail has a comment `-- Warning:`, and `add` prints it.
- A rename looks as a drop and an add do. Where it may be one, `add` stops until
  `--rename orders.total=amount` or `--no-renames` says which.
- A new column that is never NULL has a zero, an empty text or the like in the
  rows there are.
- Entities do not say indexes, checks, defaults, or what a computed column is
  made of. Write those into the file; for them alone, `add --empty` makes one.
  Where the entity says that the database makes a value, and not how, the
  statement fails until that is written.
- `@hasOne` makes its key `UNIQUE`, and `@belongsTo` a foreign key. No index is
  made for a foreign key.
- **SQLite** changes little of a table that is there. For the rest a new one is
  made and the rows copied, and indexes, checks and triggers written by hand go
  with the old one: the warning says to make them again.

To see the entities, `sable db` has to be a program that has them. That is an
executable called `sable-db`, in a package the workspace names under `tools:`:

```sable
import DbTool
import ShopModel

async fn main() -> Int {
    return await DbCommand(entities: [Customer.self, Order.self]).run()
}
```

`sable-db-tool` has one without entities, for migrations written by hand.

**From inside the program:**

```sable
let migrations = try MigrationFolder.migrations(embedded: #embed(directory: "../migrations", bytes: true))
try await Migrator(migrations).migrate(source)
```

**What is done, and when:**

- The table `sable_migrations` of the database says which were applied. Those
  that are not there are applied by their versions, also one a merge brought that
  is older than others.
- **Two processes at once** apply each migration once. PostgreSQL has an advisory
  lock, waited for up to `timeout`, a minute; on SQLite each migration looks
  again within its own transaction.
- **Each is in a transaction** with its row of the history. One that fails leaves
  nothing, those before it stay, and the `MigrationError` says the statement and
  its line, what was applied and what was not begun.
- **`-- no transaction`** as the first line is for what a database refuses in one,
  such as `CREATE INDEX CONCURRENTLY`. If that fails halfway, what was done stays,
  and nothing more is applied until it is finished or taken back by hand and
  `sable db mark` says which.
- One **changed after it was applied** is an error, until it is as it was, or
  marked.
- An undo makes a dropped table or column again, without what it held.
- `sable db script` writes the SQL for one who runs it by hand, history included.
- The connection string is in `SABLE_DB_CONNECTION`. Arguments of a program can
  be seen by others of the machine.

To begin with a database that is there: `add` its first migration, and `mark` it
as applied.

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
query = query.filter(sql: "t.is_paid = ?", [.Bool(true)])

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

[QueryRowsTests.sb](../packages/sable-db/tests/QueryRowsTests.sb) runs all ten,
and more, on SQLite and PostgreSQL and expects the same rows;
[QueryTests.sb](../packages/sable-db/tests/QueryTests.sb) has the SQL of each
feature on both.

Not there: window functions, grouping the rows of a `join`, more than one `join`
in a query (relationships have no limit), and queries within that use the row
around them, but for a relationship's.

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
