import { inRepo } from '@/lib/data';
import { LEVELS, ROLE_MAP, type Level } from '@/lib/role-map';

const Mark = ({ level }: { level: Level }) => (
  <span className={`level ${level.toLowerCase()}`}>
    <i aria-hidden="true" />
    {level}
  </span>
);

export function RoleTable() {
  return (
    <>
      <dl className="levels">
        {(Object.keys(LEVELS) as Level[]).map((level) => (
          <div key={level}>
            <dt>
              <Mark level={level} />
            </dt>
            <dd>{LEVELS[level]}</dd>
          </div>
        ))}
      </dl>
      <div className="rolemap">
        {ROLE_MAP.map(({ area, rows }) => (
          <div key={area} className="area">
            <h3>{area}</h3>
            {rows.map((r) => (
              <div key={r.asks} className="need">
                <h4>{r.asks}</h4>
                <div>
                  <p>{r.here}</p>
                  <p className="look">
                    {r.look.map(([label, path]) => (
                      <a key={path} href={inRepo(path)}>
                        {label}
                      </a>
                    ))}
                  </p>
                </div>
                <div className="tested">
                  <Mark level={r.level} />
                  <p>{r.how}</p>
                </div>
              </div>
            ))}
          </div>
        ))}
      </div>
    </>
  );
}
