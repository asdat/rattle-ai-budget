// Offline example. The caller supplies authorized commands in commit order.
include!("build/budget.rs");
use std::{
    collections::BTreeMap,
    io::{self, BufRead},
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut pool: u64 = std::env::args()
        .nth(1)
        .ok_or("expected initial pool")?
        .parse()?;
    let cap = u128::from(pool);
    let mut agents = BTreeMap::<String, [u64; 4]>::new();
    for line in io::stdin().lock().lines() {
        let line = line?;
        let body = line.split('#').next().unwrap().trim();
        if body.is_empty() {
            continue;
        }
        let fields: Vec<_> = body.split_whitespace().collect();
        let [agent, id, action, units] = fields.as_slice() else {
            return Err("expected agent id action units".into());
        };
        let kind = match *action {
            "allocate" => 1,
            "reclaim" => 2,
            "reserve" => 3,
            "settle" => 4,
            "cancel" => 5,
            _ => return Err("unknown action".into()),
        };
        let [free, held, spent, last] = agents.get(*agent).copied().unwrap_or_default();
        let (p, f, h, s, l, flag) = step(
            pool,
            free,
            held,
            spent,
            last,
            id.parse()?,
            kind,
            units.parse()?,
        );
        pool = p;
        if flag == 1 {
            agents.insert(agent.to_string(), [f, h, s, l]);
        }
        let accounted: u128 = agents
            .values()
            .map(|a| u128::from(a[0]) + u128::from(a[1]) + u128::from(a[2]))
            .sum();
        assert_eq!(cap, u128::from(pool) + accounted);
        let status = if flag == 1 { "ok" } else { "deny" };
        println!("{agent} {id} {action} {status} pool={pool} free={f} held={h} spent={s} last={l}");
    }
    Ok(())
}
