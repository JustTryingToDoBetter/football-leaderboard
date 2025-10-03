import redis

r = redis.Redis(host='localhost', port=6379, decode_responses=True)
user_id = 'user:34'

pipe = r.pipeline()

pipe.zrevrank('lb:global', user_id)
pipe.zscore('lb:global', user_id)
rank, score = pipe.execute()

start = max(rank - 1, 0)
end = rank + 1
neighbours = r.zrevrange('lb:global', start, end, withscores=True)

print(f"User: {user_id}")
print(f"Rank: {rank}")
print(f"Score: {score}")