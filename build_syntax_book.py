#!/usr/bin/env python3
"""Generate a syntax-book source for the Toren Dataset: core syntax/reference examples
for many programming languages. Output: data/by_source/syntax-book.jsonl"""
import json, hashlib, os
from pathlib import Path
ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data/by_source/syntax-book.jsonl"
OUT.parent.mkdir(parents=True, exist_ok=True)

def rec(lang, topic, code, instruction=None):
    instruction = instruction or f"{lang} syntax: {topic}"
    code = code.strip()
    h = hashlib.sha256((f"syntax-book|{lang}|{topic}|{code}").encode()).hexdigest()[:16]
    return {"id":h,"source":"toren:syntax-book","source_url":"https://github.com/wigmastrrrrrrrrjr/coding-dataset",
            "license":"CC0-1.0","type":"syntax_reference","language":lang.lower(),
            "instruction":instruction,"input":"","code":code,"tests":"","url":"",
            "knowledge_date":"2026-2027"}

# (language, topic, code) entries
E = []

def add(lang, topic, code): E.append((lang, topic, code))

# ---------- Python
add("python","variables and basic types","""# variables and basic types
x = 42              # int
pi = 3.14159        # float
name = "Alice"      # str
ok = True           # bool
nothing = None      # NoneType
z = 2 + 3j          # complex
# multiple assignment
a, b, c = 1, 2, 3
a, b = b, a         # swap
# type hints (Python 3.9+)
age: int = 30
names: list[str] = ["a", "b"]
""")
add("python","strings and f-strings","""s = "hello"
m = \"\"\"multi
line\"\"\"
print(s.upper(), s[1:4], len(s))
name, n = "Toren", 7
print(f"{name} has {n} items")
print(f"{n:03d} {3.14159:.2f}")
raw = r"C:\\new\\path"
joined = ", ".join(["a","b","c"])
parts = "a,b,c".split(",")
""")
add("python","collections (list dict set tuple)","""# list
nums = [1, 2, 3]
nums.append(4); nums.extend([5,6]); nums.pop()
squares = [x*x for x in range(5)]
# tuple (immutable)
point = (10, 20)
# dict
user = {"name": "Ada", "age": 36}
user["role"] = "admin"
for k, v in user.items(): print(k, v)
d = {k: k*k for k in range(3)}
# set
s = {1,2,2,3}          # {1,2,3}
s.add(4); s.discard(1)
""")
add("python","control flow","""n = 7
if n < 0:
    print("neg")
elif n == 0:
    print("zero")
else:
    print("pos")

for i in range(5):
    if i == 3: continue
    if i == 4: break
    print(i)

while n > 0:
    n -= 1

match n:
    case 0: print("zero")
    case 1 | 2: print("small")
    case _: print("other")
""")
add("python","functions","""def greet(name: str, loud: bool = False) -> str:
    msg = f"Hello, {name}"
    return msg.upper() if loud else msg

def add(*args, **kwargs):
    return sum(args) + sum(kwargs.values())

print(add(1,2,3, x=4))

# lambda
double = lambda x: x * 2

# generator
def countdown(n):
    while n:
        yield n
        n -= 1
""")
add("python","classes and dataclasses","""from dataclasses import dataclass

class Animal:
    def __init__(self, name: str):
        self.name = name
    def speak(self) -> str:
        return "..."

class Dog(Animal):
    def speak(self) -> str:
        return f"{self.name} says woof"

@dataclass
class Point:
    x: float
    y: float
    def dist(self) -> float:
        return (self.x**2 + self.y**2) ** 0.5
""")
add("python","exceptions and context managers","""class AppError(Exception): pass

try:
    x = 1 / 0
except ZeroDivisionError as e:
    print("error:", e)
else:
    print("ok")
finally:
    print("done")

# context manager
with open("file.txt", "w", encoding="utf-8") as f:
    f.write("hello")
""")
add("python","modules imports and files","""import os
from pathlib import Path
import json, re

p = Path("data.json")
p.write_text(json.dumps({"a": 1}), encoding="utf-8")
obj = json.loads(p.read_text(encoding="utf-8"))

for root, dirs, files in os.walk("."):
    pass
""")
add("python","async await","""import asyncio

async def fetch(n):
    await asyncio.sleep(1)
    return n * 2

async def main():
    results = await asyncio.gather(fetch(1), fetch(2), fetch(3))
    print(results)

asyncio.run(main())
""")

# ---------- JavaScript
add("javascript","variables and types","""// variables and types
let x = 42;            // number
const name = "Ada";    // string (immutable binding)
var legacy = true;     // old-style (function scoped)
let nothing = null;
let undef = undefined;
let big = 9007199254740993n; // bigint
let sym = Symbol("id");
console.log(typeof x, typeof name, Array.isArray([1,2]));
""")
add("javascript","strings and template literals","""const name = "Toren";
const n = 3;
console.log(`Hello ${name}, ${n * 2} items`);
console.log("a,b,c".split(",").join("-"));
console.log("hello".includes("ell"), "hello".slice(1,4));
""")
add("javascript","arrays and objects","""const arr = [1,2,3];
arr.push(4); arr.pop();
const doubled = arr.map(x => x * 2);
const evens = arr.filter(x => x % 2 === 0);
const sum = arr.reduce((a,b) => a + b, 0);

const user = {name: "Ada", age: 36, role: "admin"};
const {name, ...rest} = user;
const copy = {...user, active: true};
const keys = Object.keys(user);
""")
add("javascript","control flow","""const n = 5;
if (n > 0) console.log("pos");
else if (n === 0) console.log("zero");
else console.log("neg");

for (let i=0;i<5;i++) console.log(i);
for (const v of [10,20,30]) console.log(v);
for (const k in {a:1,b:2}) console.log(k);

switch (n) {
  case 0: break;
  default: console.log("other");
}
""")
add("javascript","functions and arrow functions","""function add(a, b=0) { return a + b; }
const mul = (a,b) => a * b;
const fact = n => n <= 1 ? 1 : n * fact(n-1);

function sum(...nums) { return nums.reduce((a,b)=>a+b,0); }
console.log(sum(1,2,3));
""")
add("javascript","classes and prototypes","""class Animal {
  constructor(name) { this.name = name; }
  speak() { return "..."; }
}
class Dog extends Animal {
  speak() { return `${this.name} says woof`; }
}
const d = new Dog("Rex");
console.log(d.speak());
""")
add("javascript","promises and async await","""function wait(ms) { return new Promise(r => setTimeout(r, ms)); }
async function main() {
  await wait(100);
  const [a,b] = await Promise.all([Promise.resolve(1), Promise.resolve(2)]);
  console.log(a+b);
}
main().catch(console.error);
""")
add("javascript","modules","""// export
export const PI = 3.14;
export default function add(a,b){ return a+b; }
// import
import add, {PI} from "./math.js";
""")
add("javascript","DOM basics (browser)","""const btn = document.querySelector("#btn");
btn.addEventListener("click", (e) => {
  const el = document.createElement("div");
  el.textContent = "Hello";
  el.classList.add("msg");
  document.body.appendChild(el);
});
""")

# ---------- TypeScript
add("typescript","basic types and interfaces","""let n: number = 42;
let s: string = "hi";
let ok: boolean = true;
let xs: number[] = [1,2,3];
let pair: [string, number] = ["age", 30];

interface User { id: number; name: string; role?: string; }
const u: User = {id: 1, name: "Ada"};

type ID = string | number;
function printId(id: ID): void { console.log(id); }
""")
add("typescript","generics enums and unions","""function first<T>(arr: T[]): T | undefined { return arr[0]; }

enum Role { Admin="admin", User="user" }

type Result<T> = {ok: true; value: T} | {ok: false; error: string};
function wrap<T>(v: T): Result<T> { return {ok:true, value:v}; }
""")
add("typescript","classes and access modifiers","""class Service {
  private secret: string;
  protected count = 0;
  constructor(secret: string, public readonly name: string) { this.secret = secret; }
  inc(): number { return ++this.count; }
}
""")

# ---------- HTML
add("html","basic document structure","""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Toren Dataset Demo</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <header><h1>Hello</h1></header>
  <main id="app"></main>
  <script src="app.js" defer></script>
</body>
</html>
""")
add("html","common elements and forms","""<nav><a href="/">Home</a> <a href="/about">About</a></nav>
<main>
  <article>
    <h2>Title</h2>
    <p>Paragraph with <strong>bold</strong> and <em>emphasis</em>.</p>
    <ul><li>One</li><li>Two</li></ul>
    <img src="img.png" alt="description" width="320">
  </article>
  <form action="/submit" method="post">
    <label for="name">Name</label>
    <input id="name" name="name" type="text" required>
    <select name="role"><option>user</option><option>admin</option></select>
    <button type="submit">Send</button>
  </form>
</main>
<footer>&copy; 2026</footer>
""")
add("html","semantic and media elements","""<section aria-labelledby="news">
  <h2 id="news">News</h2>
  <figure>
    <img src="photo.jpg" alt="A photo">
    <figcaption>Caption</figcaption>
  </figure>
  <video controls width="480">
    <source src="v.mp4" type="video/mp4">
  </video>
  <table>
    <thead><tr><th>Name</th><th>Value</th></tr></thead>
    <tbody><tr><td>A</td><td>1</td></tr></tbody>
  </table>
</section>
""")

# ---------- CSS
add("css","selectors and basic properties","""/* selectors and basic properties */
:root { --brand: #2563eb; }
body { margin: 0; font-family: system-ui, sans-serif; color: #111; }
h1, h2 { line-height: 1.2; }
.card { padding: 1rem; border: 1px solid #ddd; border-radius: 8px; }
#main > .card:hover { border-color: var(--brand); }
a[href^="https"] { color: var(--brand); }
""")
add("css","flexbox and grid",""".row { display: flex; gap: 1rem; align-items: center; justify-content: space-between; }
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 16px;
}
""")
add("css","responsive and animation","""@media (max-width: 640px) { .row { flex-direction: column; } }
.btn { transition: transform .15s ease; }
.btn:hover { transform: translateY(-2px); }
@keyframes fade { from {opacity:0} to {opacity:1} }
.fade-in { animation: fade .3s ease-in; }
""")

# ---------- C
add("c","basic structure and types","""#include <stdio.h>
#include <stdint.h>
#include <stdbool.h>

int main(void) {
    int n = 42;
    double pi = 3.14;
    char c = 'A';
    const char *s = "hello";
    bool ok = true;
    printf("%d %.2f %s\\n", n, pi, s);
    return 0;
}
""")
add("c","pointers structs and memory","""#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { char name[32]; int age; } Person;

int main(void) {
    Person *p = malloc(sizeof(Person));
    if (!p) return 1;
    strcpy(p->name, "Ada");
    p->age = 36;
    printf("%s %d\\n", p->name, p->age);
    free(p);
    return 0;
}
""")
add("c","control flow and functions","""#include <stdio.h>
int add(int a,int b){ return a+b; }
int main(void){
    for(int i=0;i<5;i++){
        if(i%2==0) continue;
        printf("%d\\n", i);
    }
    int x = 0; while(x < 3) x++;
    return 0;
}
""")

# ---------- C++
add("cpp","basics and STL","""#include <iostream>
#include <vector>
#include <string>
#include <algorithm>
using namespace std;
int main(){
    vector<int> v = {3,1,2};
    sort(v.begin(), v.end());
    for(auto x: v) cout << x << "\\n";
    string s = "hello";
    cout << s.size() << endl;
}
""")
add("cpp","classes templates and RAII","""#include <memory>
#include <iostream>
template<typename T>
T add(T a, T b){ return a+b; }

class Box {
    int v;
public:
    explicit Box(int v): v(v) {}
    int get() const { return v; }
};
int main(){
    auto p = std::make_unique<Box>(5);
    std::cout << add(2,3) << " " << p->get() << "\\n";
}
""")

# ---------- C#
add("csharp","basics and types","""using System;
using System.Collections.Generic;
class Program {
    static void Main() {
        int n = 42;
        string name = "Ada";
        var list = new List<int>{1,2,3};
        var dict = new Dictionary<string,int>{{"a",1}};
        Console.WriteLine($"{name} {n}");
    }
}
""")
add("csharp","classes properties and LINQ","""using System;
using System.Linq;
record User(string Name, int Age);
class Demo {
    static void Main(){
        var users = new[]{ new User("Ada",36), new User("Bob",20) };
        var names = users.Where(u=>u.Age>30).Select(u=>u.Name).ToList();
        Console.WriteLine(string.Join(",", names));
    }
}
""")
add("csharp","async await","""using System;
using System.Net.Http;
using System.Threading.Tasks;
class Demo {
    static async Task<string> GetAsync(string url){
        using var http = new HttpClient();
        return await http.GetStringAsync(url);
    }
}
""")

# ---------- Java
add("java","basics and classes","""import java.util.*;
public class Main {
    public static void main(String[] args) {
        int n = 42;
        String name = "Ada";
        List<Integer> list = new ArrayList<>(List.of(1,2,3));
        Map<String,Integer> map = new HashMap<>();
        map.put("a", 1);
        System.out.println(name + " " + n);
    }
}
""")
add("java","class record and streams","""import java.util.*;
import java.util.stream.*;
record User(String name, int age) {}
class Demo {
    public static void main(String[] args){
        var users = List.of(new User("Ada",36), new User("Bob",20));
        var names = users.stream().filter(u->u.age()>30).map(User::name).toList();
        System.out.println(names);
    }
}
""")

# ---------- Go
add("go","basics and types","""package main
import "fmt"
func main(){
    var n int = 42
    s := "hello"
    xs := []int{1,2,3}
    m := map[string]int{"a":1}
    for i, v := range xs { fmt.Println(i, v) }
    fmt.Println(n, s, m)
}
""")
add("go","functions structs and methods","""package main
import "fmt"
type User struct { Name string; Age int }
func (u User) Greet() string { return "Hi " + u.Name }
func add(a,b int) int { return a+b }
func main(){ u := User{"Ada",36}; fmt.Println(u.Greet(), add(2,3)) }
""")
add("go","errors and goroutines","""package main
import ("errors"; "fmt"; "time")
func work() (int, error) { return 0, errors.New("boom") }
func main(){
    ch := make(chan int, 1)
    go func(){ time.Sleep(time.Millisecond); ch <- 42 }()
    v := <-ch
    _, err := work()
    fmt.Println(v, err)
}
""")

# ---------- Rust
add("rust","basics and ownership","""fn main() {
    let mut n: i32 = 42;
    let s = String::from("hello");
    let r = &s; // borrow
    println!("{} {} {}", n, s, r);
    n += 1;
}
""")
add("rust","structs enums and match","""#[derive(Debug)]
struct User { name: String, age: u32 }
enum Msg { Quit, Text(String) }
fn handle(m: Msg) {
    match m {
        Msg::Quit => println!("quit"),
        Msg::Text(t) => println!("{}", t),
    }
}
fn main(){ let u = User{name:"Ada".into(), age:36}; println!("{:?}", u); handle(Msg::Text("hi".into())); }
""")
add("rust","Result Option and iterators","""fn div(a:f64,b:f64)->Option<f64>{ if b==0.0 {None} else {Some(a/b)} }
fn main(){
    let v: Vec<i32> = (1..=5).filter(|x| x%2==0).map(|x| x*x).collect();
    println!("{:?} {:?}", v, div(4.0,2.0));
}
""")

# ---------- Ruby
add("ruby","basics and collections","""name = "Ada"
n = 42
arr = [1,2,3]
arr.map! { |x| x * 2 }
h = {name: "Ada", age: 36}
h.each { |k,v| puts "#{k}=#{v}" }
""")
add("ruby","classes and methods","""class User
  attr_accessor :name
  def initialize(name)
    @name = name
  end
  def greet
    "Hi #{@name}"
  end
end
puts User.new("Ada").greet
""")

# ---------- PHP
add("php","basics and arrays","""<?php
$name = "Ada";
$n = 42;
$arr = [1,2,3];
$map = ["name" => "Ada", "age" => 36];
foreach ($arr as $v) { echo $v; }
function add($a,$b){ return $a+$b; }
echo add(2,3);
?>
""")
add("php","classes","""<?php
class User {
  public function __construct(public string $name) {}
  public function greet(): string { return "Hi ".$this->name; }
}
echo (new User("Ada"))->greet();
""")

# ---------- Swift
add("swift","basics and collections","""let name: String = "Ada"
var n = 42
var arr = [1,2,3]
var dict = ["a": 1]
for (k,v) in dict { print(k,v) }
let squares = arr.map { $0 * $0 }
print(name, n, squares)
""")
add("swift","structs enums and optionals","""struct User { var name: String; var age: Int }
enum Result { case ok(Int), err(String) }
func greet(_ name: String?) -> String { return "Hi \\(name ?? "anon")" }
print(greet(nil))
""")

# ---------- Kotlin
add("kotlin","basics and collections","""fun main() {
    val name = "Ada"
    var n = 42
    val list = listOf(1,2,3)
    val map = mapOf("a" to 1)
    val squares = list.map { it * it }
    println("$name $n $squares")
}
""")
add("kotlin","classes and null safety","""data class User(val name: String, val age: Int)
fun greet(name: String?): String = "Hi ${name ?: "anon"}"
fun main(){ println(greet(null)) }
""")

# ---------- SQL
add("sql","schema and queries","""CREATE TABLE users (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  age INT,
  created_at TIMESTAMP DEFAULT NOW()
);
INSERT INTO users (name, age) VALUES ('Ada', 36);
SELECT name, age FROM users WHERE age >= 18 ORDER BY age DESC LIMIT 10;
UPDATE users SET age = 37 WHERE name = 'Ada';
DELETE FROM users WHERE id = 1;
""")
add("sql","joins and aggregation","""SELECT u.name, COUNT(o.id) AS orders
FROM users u
LEFT JOIN orders o ON o.user_id = u.id
GROUP BY u.name
HAVING COUNT(o.id) > 5
ORDER BY orders DESC;
""")

# ---------- Bash
add("bash","basics and control flow","""#!/usr/bin/env bash
set -euo pipefail
name="Toren"
echo "Hello $name"
for i in 1 2 3; do echo "$i"; done
if [[ -f "file.txt" ]]; then echo "exists"; fi
while read -r line; do echo "$line"; done < file.txt
""")
add("bash","functions and pipes","""myfn() {
  local arg="$1"
  echo "arg=$arg"
}
ls -la | grep ".py" | awk '{print $NF}'
myfn "hello"
""")

# ---------- HTML/CSS/JS combined
add("html","html css js full example","""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Counter</title>
  <style>
    body { font-family: system-ui; margin: 2rem; }
    button { padding: .5rem 1rem; }
    #count { font-size: 2rem; margin: 1rem 0; }
  </style>
</head>
<body>
  <h1>Counter</h1>
  <div id="count">0</div>
  <button id="inc">+1</button>
  <script>
    let n = 0;
    const count = document.getElementById('count');
    document.getElementById('inc').addEventListener('click', () => { n++; count.textContent = n; });
  </script>
</body>
</html>
""")

# ---------- More languages (compact)
add("lua","basics","""local x = 42
local t = {a=1, b=2}
for k,v in pairs(t) do print(k,v) end
function add(a,b) return a+b end
print(add(2,3))
""")
add("perl","basics","""use strict; use warnings;
my $name = "Ada";
my @arr = (1,2,3);
my %h = (a => 1, b => 2);
foreach my $v (@arr) { print "$v\\n"; }
sub add { my ($a,$b)=@_; return $a+$b; }
""")
add("r","basics","""x <- 42
name <- "Ada"
v <- c(1,2,3)
m <- mean(v)
df <- data.frame(name=c("A","B"), age=c(30,20))
print(df[df$age > 25,])
""")
add("haskell","basics","""factorial :: Integer -> Integer
factorial 0 = 1
factorial n = n * factorial (n-1)

main = do
  putStrLn (show (factorial 5))
  print (map (^2) [1..5])
""")
add("elixir","basics","""defmodule Demo do
  def add(a,b), do: a+b
end
list = [1,2,3]
squares = Enum.map(list, &(&1 * &1))
IO.inspect(squares)
IO.puts Demo.add(2,3)
""")
add("dart","basics","""void main() {
  var name = 'Ada';
  int n = 42;
  var list = [1,2,3];
  var squares = list.map((x) => x*x).toList();
  print('$name $n $squares');
}
""")
add("scala","basics","""object Main extends App {
  case class User(name: String, age: Int)
  val users = List(User("Ada",36), User("Bob",20))
  val names = users.filter(_.age > 30).map(_.name)
  println(names)
}
""")
add("powershell","basics","""$name = "Ada"
$nums = 1,2,3
$nums | ForEach-Object { $_ * 2 }
if (Test-Path "file.txt") { Get-Content "file.txt" }
function Add($a,$b){ $a+$b }
Add 2 3
""")
add("matlab","basics","""x = 1:10;
y = x.^2;
disp(sum(y));
A = [1 2; 3 4];
disp(A * A);
""")
add("fortran","basics","""program hello
  implicit none
  integer :: i, s
  s = 0
  do i = 1, 10
    s = s + i
  end do
  print *, "sum=", s
end program hello
""")
add("assembly","x86-64 basics (nasm)","""; x86-64 Linux, NASM syntax: exit(0)
section .text
global _start
_start:
    mov rax, 60   ; sys_exit
    xor rdi, rdi  ; status 0
    syscall
""")
add("yaml","basics","""name: toren-dataset
version: 1
languages:
  - python
  - javascript
  - html
meta:
  year: 2026
  end: 2027
""")
add("json","basics","""{
  "name": "toren-dataset",
  "year": 2026,
  "end": 2027,
  "languages": ["python", "javascript", "html", "css"],
  "ok": true
}
""")

# write
seen = set()
count = 0
with open(OUT, "w", encoding="utf-8") as f:
    for lang, topic, code in E:
        r = rec(lang, topic, code)
        k = r["id"]
        if k in seen: continue
        seen.add(k)
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
        count += 1
print(f"wrote {count} syntax records to {OUT}")
