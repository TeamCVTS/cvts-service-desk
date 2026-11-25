select email,
  case
    when encrypted_password is null then 'NO PASSWORD'
    when encrypted_password like '$2%' then 'bcrypt hash present'
    else 'weird hash format'
  end as password_status
from auth.users
order by email;