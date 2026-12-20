from backend.recommendations.signals import profile

def receipt(i,k=1,s=5,status='paid',stage='delivered'):
    return dict(id=i,payment=status,stage=stage,bill=dict(outlet=k),feedback=dict(stars=s))

if __name__=='__main__':
    p,n=profile([receipt(1),receipt(1),receipt(2,s=1),receipt(3,2,3),
                 receipt(4,status='refunded'),receipt(5,stage='placed')])
    assert p=={1:1.5} and n=={1:2*.85**2}
    assert profile([receipt(1),receipt(2)])[0][1]>1.5
    assert not profile([receipt(i,s=3) for i in range(10)]+[receipt(10)])[0]
    print('Receipt deduplication, repeats, ratings, refunds, pending orders and window OK')
