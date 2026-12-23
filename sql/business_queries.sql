-- 1. Reconcile the order ledger
SELECT COUNT(*) orders, SUM(units) units, ROUND(SUM(revenue),2) revenue, AVG(revenue) aov, AVG(price) price, AVG(rating) rating FROM sales;

-- 2. Audit inconsistent receipts
SELECT * FROM sales WHERE ROUND(price*units,2) <> ROUND(revenue,2);

-- 3. Inspect the largest low-rated orders
SELECT * FROM sales WHERE rating < 3 ORDER BY revenue DESC LIMIT 10;

-- 4. Measure category mix
SELECT category, SUM(revenue) sales_inr, SUM(units) units, AVG(price) price, AVG(rating) rating, SUM(revenue)/SUM(SUM(revenue)) OVER () share FROM sales GROUP BY category ORDER BY sales_inr DESC;

-- 5. Find established products below three stars
SELECT product, COUNT(rating) reviews, AVG(rating) stars FROM sales GROUP BY product HAVING COUNT(rating)>=20 AND AVG(rating)<3 ORDER BY stars;

-- 6. Top ten products by revenue
SELECT product, SUM(revenue) total FROM sales GROUP BY product ORDER BY total DESC, product LIMIT 10;

-- 7. Bottom ten products by revenue
SELECT product, SUM(revenue) total FROM sales GROUP BY product ORDER BY total ASC, product LIMIT 10;

-- 8. Top ten products by units
SELECT product, SUM(units) total FROM sales GROUP BY product ORDER BY total DESC, product LIMIT 10;

-- 9. Bottom ten products by units
SELECT product, SUM(units) total FROM sales GROUP BY product ORDER BY total ASC, product LIMIT 10;

-- 10. Compare sales by ordered
SELECT ordered, COUNT(*) orders, SUM(revenue) sales_inr, AVG(revenue) aov, AVG(rating) stars FROM sales GROUP BY ordered ORDER BY ordered;

-- 11. Compare sales by month
SELECT month, COUNT(*) orders, SUM(revenue) sales_inr, AVG(revenue) aov, AVG(rating) stars FROM sales GROUP BY month ORDER BY month;

-- 12. Compare sales by quarter
SELECT quarter, COUNT(*) orders, SUM(revenue) sales_inr, AVG(revenue) aov, AVG(rating) stars FROM sales GROUP BY quarter ORDER BY quarter;

-- 13. Compare sales by weekday
SELECT weekday, COUNT(*) orders, SUM(revenue) sales_inr, AVG(revenue) aov, AVG(rating) stars FROM sales GROUP BY weekday ORDER BY weekday;

-- 14. Compare sales by payment
SELECT payment, COUNT(*) orders, SUM(revenue) sales_inr, AVG(revenue) aov, AVG(rating) stars FROM sales GROUP BY payment ORDER BY payment;

-- 15. Compare sales by category, payment
SELECT category, payment, COUNT(*) orders, SUM(revenue) sales_inr, AVG(revenue) aov, AVG(rating) stars FROM sales GROUP BY category, payment ORDER BY category, payment;

-- 16. Compare weekend order economics
SELECT CASE WHEN weekend THEN 'Weekend' ELSE 'Weekday' END segment, COUNT(*) orders, AVG(revenue) aov, SUM(revenue) total FROM sales GROUP BY segment;

-- 17. Identify orders above overall average
SELECT * FROM sales WHERE revenue > (SELECT AVG(revenue) FROM sales) ORDER BY revenue DESC;

-- 18. Rank products within categories by sales
SELECT category, product, SUM(revenue) total, RANK() OVER(PARTITION BY category ORDER BY SUM(revenue) DESC) position FROM sales GROUP BY category, product;

-- 19. Rank payment methods by frequency including ties
SELECT payment, COUNT(*) orders, DENSE_RANK() OVER(ORDER BY COUNT(*) DESC) position FROM sales GROUP BY payment;

-- 20. Find each product’s biggest order
WITH ranked AS (SELECT *, ROW_NUMBER() OVER(PARTITION BY product ORDER BY revenue DESC, order_id) rn FROM sales)
SELECT * FROM ranked WHERE rn=1;

-- 21. Track lifetime revenue by active date
SELECT ordered, SUM(SUM(revenue)) OVER(ORDER BY ordered) running_inr FROM sales GROUP BY ordered;

-- 22. Smooth daily sales over seven active dates
SELECT ordered, AVG(SUM(revenue)) OVER(ORDER BY ordered ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) moving_avg FROM sales GROUP BY ordered;

-- 23. Compare adjacent complete calendar months
WITH bounds AS (SELECT MIN(ordered) lo, MAX(ordered) hi FROM sales),
monthly AS (SELECT month, SUM(revenue) total FROM sales, bounds
 WHERE month||'-01' >= lo AND date(month||'-01','+1 month','-1 day') <= hi GROUP BY month),
changes AS (SELECT *, LAG(total) OVER(ORDER BY month) prev, LAG(month) OVER(ORDER BY month) prior_month,
 LEAD(total) OVER(ORDER BY month) next_observed FROM monthly)
SELECT *, CASE WHEN date(prior_month||'-01','+1 month')=month||'-01' THEN total/NULLIF(prev,0)-1 END growth FROM changes ORDER BY month;

-- 24. Measure product concentration
WITH p AS (SELECT product, SUM(revenue) total FROM sales GROUP BY product),
curve AS (SELECT *, SUM(total) OVER(ORDER BY total DESC,product) running, SUM(total) OVER() overall FROM p)
SELECT product,total,running/overall cumulative_share,
 CASE WHEN (running-total)/overall < .8 THEN 'A' WHEN (running-total)/overall < .95 THEN 'B' ELSE 'C' END abc FROM curve ORDER BY total DESC,product;

-- 25. Identify weekly peaks by Monday start
SELECT date(ordered,'-6 days','weekday 1') monday, SUM(revenue) total FROM sales GROUP BY monday ORDER BY total DESC;

-- 26. Compare the distribution of stars by category
SELECT category, rating, COUNT(*) orders FROM sales WHERE rating IS NOT NULL GROUP BY category,rating ORDER BY category,rating;

-- 27. Find products exceeding average product revenue
WITH p AS (SELECT product, SUM(revenue) total FROM sales GROUP BY product) SELECT * FROM p WHERE total>(SELECT AVG(total) FROM p) ORDER BY total DESC;

-- 28. Find the leading payment choices per category
WITH counts AS (SELECT category,payment,COUNT(*) orders,RANK() OVER(PARTITION BY category ORDER BY COUNT(*) DESC) pos FROM sales GROUP BY category,payment)
SELECT * FROM counts WHERE pos=1;
