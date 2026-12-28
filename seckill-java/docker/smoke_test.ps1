# =====================================================================
# 秒杀链路冒烟测试（PowerShell）
# 用途：验证「Redis 扣减 -> Kafka 排队 -> MySQL 落库」三环是否打通
#
# 用法：
#   powershell -File seckill-java/docker/smoke_test.ps1
#   powershell -File seckill-java/docker/smoke_test.ps1 -ActivityId 1 -Count 10
# =====================================================================
param(
    [long]$ActivityId = 1,
    [int]$Count = 10,
    [string]$BaseUrl = "http://localhost:8088"
)

$ErrorActionPreference = "Stop"

function Post($path) {
    Invoke-RestMethod -Uri "$BaseUrl$path" -Method Post -TimeoutSec 30
}

Write-Host "`n[1/5] 健康检查" -ForegroundColor Cyan
$health = Invoke-RestMethod -Uri "$BaseUrl/api/admin/health" -TimeoutSec 15
$health | ConvertTo-Json -Compress | Write-Host

Write-Host "`n[2/5] 重置现场（清 Redis key + 清本场订单）" -ForegroundColor Cyan
$reset = Post "/api/admin/reset?activityId=$ActivityId&dropOrders=true"
Write-Host ($reset.data | ConvertTo-Json -Compress)

Write-Host "`n[3/5] 预热库存到 Redis" -ForegroundColor Cyan
$warm = Post "/api/admin/warmup?activityId=$ActivityId"
Write-Host ($warm.data | ConvertTo-Json -Compress)

$before = Invoke-RestMethod -Uri "$BaseUrl/api/admin/stats?activityId=$ActivityId" -TimeoutSec 15
Write-Host "预热后状态: $($before.data | ConvertTo-Json -Compress)"

Write-Host "`n[4/5] 连发 $Count 次下单请求" -ForegroundColor Cyan
# 取该活动前几个 SKU 用于下单
$skuRows = docker exec -e MYSQL_PWD=flashbuy123 fb-mysql-master mysql -uroot -N -e `
    "SELECT sku_id FROM seckill.seckill_item WHERE activity_id=$ActivityId ORDER BY sku_id LIMIT 3;" 2>$null
$skus = @($skuRows | Where-Object { $_ -match '^\d+$' } | ForEach-Object { [long]$_ })
if ($skus.Count -eq 0) { throw "活动 $ActivityId 没有 SKU，请检查 seckill_item 表" }
$skuId = $skus[0]
Write-Host "本次使用 SKU: $skuId"

$ok = 0; $soldOut = 0; $other = 0
for ($i = 1; $i -le $Count; $i++) {
    $body = @{
        requestId  = [guid]::NewGuid().ToString()
        userId     = 100000 + $i        # 不同用户，避免被限购拦截
        activityId = $ActivityId
        skuId      = $skuId
    } | ConvertTo-Json
    try {
        $r = Invoke-RestMethod -Uri "$BaseUrl/api/seckill/order" -Method Post `
            -ContentType "application/json" -Body $body -TimeoutSec 15
        if ($r.code -eq 0) { $ok++ }
        elseif ($r.code -eq 1001) { $soldOut++ }
        else { $other++; Write-Host "  非预期返回: $($r.code) $($r.msg)" -ForegroundColor Yellow }
    } catch {
        $other++
        Write-Host "  请求异常: $($_.Exception.Message)" -ForegroundColor Red
    }
}
Write-Host "下单结果：成功 $ok / 售罄 $soldOut / 其它 $other"

Write-Host "`n[5/5] 等待消费端落库后核对一致性" -ForegroundColor Cyan
Start-Sleep -Seconds 5
$after = Invoke-RestMethod -Uri "$BaseUrl/api/admin/stats?activityId=$ActivityId" -TimeoutSec 15
$after.data | ConvertTo-Json -Compress | Write-Host

$d = $after.data
if ($d.consistent) {
    Write-Host "`n一致性校验通过：预置库存 $($d.presetStock) - 已落库 $($d.mysqlOrders) = Redis 剩余 $($d.redisRemain)" -ForegroundColor Green
} else {
    Write-Host "`n一致性校验未通过，差值 $($d.diff)" -ForegroundColor Red
    Write-Host "  常见原因：消费端还没追上（再等几秒重试），或 Kafka 消息未发出" -ForegroundColor Yellow
}

Write-Host "`n最近 3 笔订单：" -ForegroundColor Cyan
docker exec -e MYSQL_PWD=flashbuy123 fb-mysql-master mysql -uroot -e `
    "SELECT order_no, user_id, sku_id, price, create_time FROM seckill.orders o JOIN seckill.order_item i USING(order_no) WHERE o.activity_id=$ActivityId ORDER BY order_no DESC LIMIT 3;" 2>$null
