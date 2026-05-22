"""
Risk Manager - Kontrol exposure dan stop loss
"""
from config import MAX_POSITION_SIZE, MAX_TOTAL_EXPOSURE, STOP_LOSS_PCT

class RiskManager:
    def __init__(self):
        self.positions = {}  # token_id -> {size, entry_price, side}
        self.total_exposure = 0
    
    def can_open_position(self, size):
        """Cek apakah posisi baru boleh dibuka"""
        if size > MAX_POSITION_SIZE:
            print(f"[Risk] Position size {size} exceeds max {MAX_POSITION_SIZE}")
            return False
        
        if self.total_exposure + size > MAX_TOTAL_EXPOSURE:
            print(f"[Risk] Total exposure would exceed max {MAX_TOTAL_EXPOSURE}")
            return False
        
        return True
    
    def add_position(self, token_id, size, entry_price, side):
        """Catat posisi baru"""
        self.positions[token_id] = {
            "size": size,
            "entry_price": entry_price,
            "side": side,
            "current_price": entry_price
        }
        self.total_exposure += size
        print(f"[Risk] Position added: {token_id[:20]}... size={size} entry={entry_price}")
    
    def update_price(self, token_id, current_price):
        """Update harga posisi dan cek stop loss"""
        if token_id not in self.positions:
            return None
        
        pos = self.positions[token_id]
        pos["current_price"] = current_price
        
        # Hitung P&L
        entry = pos["entry_price"]
        pnl_pct = (current_price - entry) / entry
        
        if pos["side"] == "SELL":
            pnl_pct = -pnl_pct
        
        # Cek stop loss
        if pnl_pct <= -STOP_LOSS_PCT:
            print(f"[Risk] STOP LOSS triggered for {token_id[:20]}... PnL: {pnl_pct:.1%}")
            return "STOP_LOSS"
        
        return None
    
    def remove_position(self, token_id):
        """Hapus posisi (setelah close)"""
        if token_id in self.positions:
            size = self.positions[token_id]["size"]
            self.total_exposure -= size
            del self.positions[token_id]
    
    def get_summary(self):
        """Summary posisi saat ini"""
        return {
            "total_positions": len(self.positions),
            "total_exposure": self.total_exposure,
            "max_exposure": MAX_TOTAL_EXPOSURE,
            "utilization": f"{(self.total_exposure/MAX_TOTAL_EXPOSURE)*100:.1f}%"
        }
